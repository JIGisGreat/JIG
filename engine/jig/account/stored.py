"""The account as it's kept: `account.json` in the config folder, readable only by the user
running JIG (docs/architecture/sign-in/account.md#the-account), read and written, and checking a
sign-in's username, password and code. `changes.py` changes it once signed in, and `account.py`
sets it up."""

from __future__ import annotations

import base64
import contextlib
import hmac
import os
import threading
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..file_lock import held
from ..messages import Said
from ..storage import read_json, write_json
from . import keys, totp

VERSION = 1
MAX_USERNAME = 64


class AccountError(Said, ValueError):
    """Something the user can put right: said as it is."""


class Wrong(AccountError):
    """A password or code that's wrong, rather than one that isn't allowed: a wrong try."""


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def check_username(username: str) -> str:
    name = username.strip()
    if not name:
        raise AccountError("Enter a username")
    if len(name) > MAX_USERNAME:
        raise AccountError("A username is at most {most} characters", most=MAX_USERNAME)
    if any(unicodedata.category(c).startswith("C") for c in name):
        raise AccountError("A username can't have control characters")
    return name


def _same_name(a: str, b: str) -> bool:
    """Trimmed, any case."""
    norm = lambda s: unicodedata.normalize("NFKC", s.strip()).casefold().encode()  # noqa: E731
    return hmac.compare_digest(norm(a), norm(b))


def _password(password: str) -> None:
    try:
        keys.check_password(password)
    except ValueError as e:
        raise AccountError(str(e)) from None


@dataclass
class Checked:
    """A sign-in that passed: with a recovery code, how many are left."""

    recovery_codes_left: int | None = None


@dataclass
class Pending:
    """Setup's second step, in memory only until the code from the app confirms it."""

    username: str
    password: dict
    key: bytes
    seed: bytes
    # The account was there already, its authenticator removed (`jig reset-password
    # --authenticator`): only the authenticator and recovery codes are new.
    existing: bool


class Stored:
    """The account as the running engine has it, read again when `account.json` changes on disk
    (`jig reset-password`), which locks the secrets and tells `listeners`. `keyed` are told the
    data key whenever it's given or taken away: the secrets are opened with it
    (docs/architecture/sign-in/secrets.md#secrets)."""

    def __init__(self, file: Path):
        self.file = file
        self._lock = threading.RLock()
        self._data: dict[str, Any] | None = None
        self._stat: tuple | None = None
        self._data_key: bytes | None = None
        self.pending: Pending | None = None
        # A new authenticator's seed, in memory until a code from the app confirms it (`Changes`).
        self.replacing: bytes | None = None
        self.listeners: set[Callable[[], None]] = set()
        self.keyed: set[Callable[[bytes | None], None]] = set()
        # Told the old data key and a new one, to seal the secrets again with the new one before
        # the account keeps it (`Changes.new_recovery_key`).
        self.resealing: set[Callable[[bytes, bytes], None]] = set()
        self._read()

    @property
    def data_key(self) -> bytes | None:
        """The data key, once the password has unlocked it: None while the secrets are locked."""
        return self._data_key

    @data_key.setter
    def data_key(self, key: bytes | None) -> None:
        changed = key != self._data_key
        self._data_key = key
        if changed:
            for listener in list(self.keyed):
                listener(key)

    # ── Reading and writing ─────────────────────────────────────────────────

    def _file_stat(self) -> tuple | None:
        try:
            s = self.file.stat()
        except FileNotFoundError:
            return None
        return (s.st_ino, s.st_mtime_ns, s.st_size)

    def _read(self) -> None:
        self._stat = self._file_stat()
        data = read_json(self.file) if self._stat else {}
        self._data = data if data.get("password") else None

    def data(self) -> dict[str, Any] | None:
        """The account, read again if the file changed since."""
        with self._lock:
            if self._file_stat() != self._stat:
                self._read()
                self.data_key = None
                self.pending = None
                self.replacing = None
                for listener in list(self.listeners):
                    listener()
            return self._data

    def _write(self, data: dict[str, Any]) -> None:
        """Written only over what was read: a `jig reset-password` meanwhile, under the same lock,
        is read instead, and the change refused."""
        with held(lock_file(self.file)):
            moved = self._file_stat() != self._stat
            if not moved:
                write(self.file, data)
                self._data = data
                self._stat = self._file_stat()
        if moved:
            self.data()
            raise AccountError("The account was changed on the machine meanwhile: try again")

    def change(self, change: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        """Write the account as `change` makes it from what's there: for what's kept beside the
        sign-in, the tokens."""
        with self._lock:
            data = self.data()
            if data is None:
                raise AccountError("Set up JIG's account first")
            self._write(change(data))

    # ── State ───────────────────────────────────────────────────────────────

    @property
    def exists(self) -> bool:
        return self.data() is not None

    def needs_setup(self) -> bool:
        """No account, or one whose authenticator was removed."""
        data = self.data()
        return data is None or "totp" not in data

    @property
    def username(self) -> str | None:
        data = self.data()
        return data["username"] if data else None

    @property
    def locked(self) -> bool:
        self.data()  # a reset on disk locks
        return self.data_key is None

    # ── Signing in ──────────────────────────────────────────────────────────

    def _checked(
        self, data: dict[str, Any], password: str, code: str
    ) -> tuple[bytes, dict[str, Any], Checked] | None:
        """The password and a code from the authenticator or a recovery code: the password's key,
        the account with the code used up, and what passed; None if either is wrong."""
        key = keys.verify_password(data["password"], password)
        # The code is checked whether the password was right or not: a recovery code's scrypt
        # run only after a right one would say by the time taken that it was.
        checked = Checked()
        if totp.is_code(code):
            seed = base64.b64decode(data["totp"]["seed"])
            found = totp.matching_step(seed, code, int(data["totp"].get("last_step", -1)))
            if key is None or found is None:
                return None
            data = {**data, "totp": {**data["totp"], "last_step": found}}
        else:
            codes = data.get("recovery_codes") or {}
            i = keys.recovery_code_index(codes, code)
            if key is None or i is None:
                return None
            left = [h for n, h in enumerate(codes["hashes"]) if n != i]
            data = {**data, "recovery_codes": {**codes, "hashes": left}}
            checked.recovery_codes_left = len(left)
        return key, data, checked

    def check(self, username: str, password: str, code: str) -> Checked | None:
        """The username, password and a code from the authenticator or a recovery code: None if
        any is wrong, without saying which. Passing unlocks the secrets."""
        with self._lock:
            data = self.data()
            if data is None or "totp" not in data:
                return None
            # The password is always hashed, so a wrong name takes as long as a wrong password.
            passed = self._checked(data, password, code)
            if passed is None or not _same_name(username, data["username"]):
                return None
            key, data, checked = passed
            self._write(data)
            self.data_key = keys.unwrap(key, data["data_key"]["password"])
            return checked

    def verify_password(self, password: str) -> bool:
        """The password alone, as unlocking after a restart asks it; right, it unlocks."""
        with self._lock:
            data = self.data()
            if data is None:
                return False
            key = keys.verify_password(data["password"], password)
            if key is None:
                return False
            self.data_key = keys.unwrap(key, data["data_key"]["password"])
            return True

    def unlock_with_recovery_key(self, recovery_key: str) -> bool:
        """The recovery key, as the key file holds it (`key_file.py`); right, it unlocks."""
        with self._lock:
            data = self.data()
            if data is None:
                return False
            try:
                wrapping = keys.recovery_key_wrap(recovery_key)
                self.data_key = keys.unwrap(wrapping, data["data_key"]["recovery"])
            except keys.WrongKey:
                return False
            return True


def lock_file(file: Path) -> Path:
    """Held by whatever reads `account.json` to write it, the engine or `jig reset-password`."""
    return file.with_name(file.name + ".lock")


def write(file: Path, data: dict[str, Any]) -> None:
    """`account.json`, readable by the user running JIG alone."""
    write_json(file, data, mode=0o600)
    # A file from before, made with a wider mode, is narrowed too.
    with contextlib.suppress(OSError):
        os.chmod(file, 0o600)

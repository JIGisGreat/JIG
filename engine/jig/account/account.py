"""The one account (docs/architecture/sign-in/account.md#the-account): `Account`, as `stored.py`
keeps it and `changes.py` changes it, with setup, and a new password from the command line."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..file_lock import held
from ..storage import read_json
from . import keys, totp
from .changes import Changes
from .stored import (
    VERSION,
    AccountError,
    Checked,
    Pending,
    Wrong,
    _b64,
    _password,
    _same_name,
    check_username,
    lock_file,
    write,
)

__all__ = [
    "Account",
    "AccountError",
    "Checked",
    "Pending",
    "Reset",
    "Wrong",
    "reset_password",
    "write",
]


@dataclass
class Reset:
    """What `jig reset-password` did: whether the secrets were kept, and the new recovery key
    when they weren't."""

    kept: bool
    recovery_key: str | None
    # Without the recovery key, the secrets removed from `settings.json`, to enter again.
    removed: list[str] = field(default_factory=list)


class Account(Changes):
    """The account: `Stored`'s reading and checking, `Changes`' changes, and setup."""

    # ── Setup (docs/architecture/sign-in/account.md#setup) ──────────────────────────

    def begin_setup(self, username: str, password: str) -> dict[str, str]:
        """The username and password, and a new authenticator's seed to add to the app: its
        `otpauth://` link and the key as text. With an account whose authenticator was removed,
        they must be its own."""
        with self._lock:
            data = self.data()
            if data is not None and "totp" in data:
                raise AccountError("The account is set up already")
            name = check_username(username)
            if data is not None:
                key = keys.verify_password(data["password"], password)
                if key is None or not _same_name(name, data["username"]):
                    raise Wrong("The username or password is wrong")
                self.pending = Pending(
                    data["username"], data["password"], key, totp.new_seed(), True
                )
            else:
                _password(password)
                stored, key = keys.hash_password(password)
                self.pending = Pending(name, stored, key, totp.new_seed(), False)
            seed = self.pending.seed
            return {"link": totp.link(seed, self.pending.username), "key": totp.as_text(seed)}

    def finish_setup(self, code: str) -> dict[str, Any]:
        """The code from the app confirms the seed was added. Writes the account, unlocked, and
        gives the recovery codes and, for a new account, the recovery key, shown once."""
        with self._lock:
            pending = self.pending
            if pending is None:
                raise AccountError("Start setup again: enter the username and password")
            found = totp.matching_step(pending.seed, code, -1)
            if found is None:
                raise Wrong("That code isn't right: check the app's clock, and try the next code")
            codes, stored_codes = keys.new_recovery_codes()
            the_totp = {"seed": _b64(pending.seed), "last_step": found}
            recovery_key = None
            data = self.data()
            if pending.existing and data is not None:
                data = {**data, "totp": the_totp, "recovery_codes": stored_codes}
                data_key = keys.unwrap(pending.key, data["data_key"]["password"])
            else:
                data_key = keys.new_data_key()
                recovery_key = keys.new_recovery_key()
                data = {
                    "version": VERSION,
                    "username": pending.username,
                    "password": pending.password,
                    "totp": the_totp,
                    "recovery_codes": stored_codes,
                    "data_key": {
                        "password": keys.wrap(pending.key, data_key),
                        "recovery": keys.wrap(keys.recovery_key_wrap(recovery_key), data_key),
                    },
                    "tokens": [],
                }
            self._write(data)
            self.pending = None
            self.data_key = data_key
            return {"recovery_codes": codes, "recovery_key": recovery_key}


def reset_password(
    file: Path,
    password: str,
    recovery_key: str = "",
    authenticator: bool = False,
    settings: Path | None = None,
    sessions: Path | None = None,
    projects: Path | None = None,
) -> Reset:
    """A new password, from the command line (docs/architecture/sign-in/account.md#recovery). With
    the recovery key, the data key is wrapped for the new password and the secrets are kept; without
    it, there's a new data key and a new recovery key, and the secrets sealed in `settings` and
    the projects in `projects`, which nothing can open now, are removed. `authenticator` removes
    the authenticator, to set up again at the next sign-in. Every session in `sessions` ends, the
    engine stopped or not."""
    # Under the engine's lock: a running engine doesn't write what it read before over this.
    with held(lock_file(file)):
        data = read_json(file) if file.exists() else {}
        if not data.get("password"):
            raise AccountError("There's no account yet: open JIG to set one up")
        _password(password)
        data_key = None
        if recovery_key.strip():
            try:
                wrapping = keys.recovery_key_wrap(recovery_key)
                data_key = keys.unwrap(wrapping, data["data_key"]["recovery"])
            except keys.WrongKey:
                raise AccountError(
                    "That recovery key doesn't open this account's secrets"
                ) from None
        new_key = None
        removed: list[str] = []
        if data_key is None:
            if settings is not None:
                # Before the account changes, so the engine reads them gone as it locks.
                from ..environment import forget_sealed

                removed = forget_sealed(settings)
            if projects is not None:
                from ..projects.settings import forget_sealed as forget_projects

                removed += forget_projects(projects)
            data_key = keys.new_data_key()
            new_key = keys.new_recovery_key()
            data["data_key"] = {"recovery": keys.wrap(keys.recovery_key_wrap(new_key), data_key)}
        stored, key = keys.hash_password(password)
        data["password"] = stored
        data["data_key"] = {**data["data_key"], "password": keys.wrap(key, data_key)}
        if authenticator:
            data.pop("totp", None)
        write(file, data)
    if sessions is not None:
        # A running engine ends its own as it sees the account change; a stopped one reads none.
        from .sessions import forget_all

        forget_all(sessions)
    return Reset(kept=new_key is None, recovery_key=new_key, removed=removed)

"""Environment variables managed from Preferences
(docs/architecture/deployment/settings.md#settings).

The engine starts with the environment the OS gave it. Variables added, changed or
removed in Preferences are saved in ``settings.json`` and applied on top of that, to JIG's
environment (`Environment.environ`): settings such as ``OLLAMA_HOST`` read it, and the programs
nodes run are given it. The engine's own process environment gets only what the engine itself
reads there (`engine_reads`: JIG's own, the time zone, proxies and certificates), so nothing else
set in Preferences loads into the engine or the helpers it starts
(docs/architecture/deployment/settings.md#jigs-environment). Changes apply immediately, except to
variables only read at startup (where the engine listens, where it keeps its files). Nothing
outside JIG is changed.

The secret ones are sealed with the account's data key in ``settings.json``, and are in the
environment only once the password has unlocked them after a start
(docs/architecture/sign-in/secrets.md#secrets)."""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable, MutableMapping
from pathlib import Path
from typing import Any

from .account import keys
from .messages import Said
from .storage import read_json, write_json
from .variable_guards import engine_reads
from .variable_guards import guarded as guarded

NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MAX_VALUE = 32_767  # Windows' limit for one variable

# Read once when the engine starts: changing them needs a restart.
STARTUP_ONLY = frozenset(
    {
        "JIG_HOST",
        "JIG_PORT",
        "JIG_HOME",
        "JIG_CONFIG_DIR",
        "JIG_DATA_DIR",
        "JIG_CACHE_DIR",
        "JIG_FILES_DIR",
        "JIG_LOGS_DIR",
        "JIG_STATIC_DIR",
        "JIG_SURREALDB_DIR",
        "JIG_LOG_MAX_MB",
        "JIG_LOG_KEEP",
        "JIG_LOG_DAYS",
        "JIG_ACTIVITY_MAX_MB",
        "JIG_ACTIVITY_KEEP",
        "JIG_ACTIVITY_DAYS",
        "JIG_TERMINAL",
        "JIG_CONTAINERS",
        "JIG_WATCH_POLLING",
        "JIG_ALLOWED_HOSTS",
        "JIG_TRUSTED_PROXIES",
        "JIG_PUBLIC_PORT",
        "JIG_PUBLIC_HOST",
    }
)

# Only from the system's environment (compose, the OS): Preferences refuses to save them and one
# found in `settings.json` is ignored, so nothing that writes the file can turn sign-in off or name
# a key file for the next start, and the database's password, which the engine needs before anyone
# signs in, is never kept with the sealed secrets
# (docs/architecture/sign-in/account.md#turning-it-off). Where it listens is chosen before
# `settings.json` is read, so a saved one would never apply, and would only tell the Terminal and
# the access checks an address other than the one bound. The names JIG answers to and the proxies
# it believes are the access checks' own, so nothing that writes the file can widen them either.
SYSTEM_ONLY = frozenset(
    {
        "JIG_AUTHENTICATION",
        "JIG_KEY_FILE",
        "JIG_DATABASE_PASSWORD",
        "JIG_HOST",
        "JIG_PORT",
        "JIG_ALLOWED_HOSTS",
        "JIG_TRUSTED_PROXIES",
    }
)

# JIG's own variables are the user's: Preferences changes them, nodes don't, so a workflow or an
# agent can't turn the Terminal on, open JIG to the network, serve another editor, or point it at
# another account's folders for the next start.
OWN_PREFIX = "JIG_"


def users_only(name: str) -> bool:
    """One of JIG's own variables, which only the user changes. Windows' names ignore case."""
    return name.upper().startswith(OWN_PREFIX)


# The names whose values are secrets, sealed, and hidden until shown in Preferences. An author's
# name isn't one (JIG_ASSET_AUTHOR, GIT_AUTHOR_NAME: it's published with what they made), nor a
# switch for authentication (JIG_AUTHENTICATION, on or off), though AUTHORIZATION is.
SECRET_NAME = re.compile(
    r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|AUTH(?!ORS?(?:_|$)|ENTICATION)", re.IGNORECASE
)


class InvalidVariable(Said, ValueError):
    pass


def _stored(data: dict[str, Any]) -> dict[str, Any]:
    stored = data.get("environment", {})
    return stored if isinstance(stored, dict) else {}


def _sealed(value: Any) -> str | None:
    """A sealed value's text, as `settings.json` keeps it: `{"sealed": "<base64>"}`."""
    if isinstance(value, dict) and isinstance(value.get("sealed"), str):
        return value["sealed"]
    return None


def forget_sealed(settings_file: Path) -> list[str]:
    """Remove the sealed values from `settings.json`, for `jig reset-password` without the
    recovery key, when nothing can open them again: their names, to enter again."""
    data = read_json(settings_file)
    stored = _stored(data)
    names = sorted(k for k, v in stored.items() if _sealed(v) is not None)
    if names:
        data["environment"] = {k: v for k, v in stored.items() if k not in names}
        write_json(settings_file, data)
    return names


class Environment:
    def __init__(
        self,
        settings_file: Path,
        environ: MutableMapping[str, str] | None = None,
        process: MutableMapping[str, str] | None = None,
    ):
        self.file = settings_file
        # The engine's process environment (`os.environ`, or a test's), which gets only what the
        # engine reads itself (`engine_reads`); None when only `environ` was given (tests).
        if process is None and environ is None:
            process = os.environ
        self.process = process
        # JIG's environment: the OS's, with Preferences' changes over it.
        if environ is None:
            environ = dict(process or {})
        self.environ: MutableMapping[str, str] = environ
        # What the OS gave the engine, before JIG's own changes.
        self.inherited = dict(self.environ)
        # Whether there's an account to seal secrets with (`app.py` sets it). Without one they
        # stay plain; with one, locked, a secret can't be saved.
        self.sealing: Callable[[], bool] = lambda: False
        # The data key, once the password has unlocked it.
        self.key: bytes | None = None
        if self._load():
            self._save()
        # What the engine started with: a startup-only variable that differs takes a restart.
        self.started = dict(self.environ)

    def _load(self) -> bool:
        """Read and apply what's saved: whether system-only ones were dropped, to save again."""
        data = read_json(self.file)
        stored = _stored(data)
        # name -> value applied, or None for a variable JIG removes.
        self.saved: dict[str, str | None] = {
            k: v for k, v in stored.items() if NAME.match(k) and (v is None or isinstance(v, str))
        }
        # A system-only one is left out, and dropped from the file.
        ignored = {k for k in [*stored, *self.saved] if k in SYSTEM_ONLY}
        for name in ignored:
            self.saved.pop(name, None)
        # name -> its sealed value, each one sealed, opened or not: locked are those not in `saved`.
        self.sealed: dict[str, str] = {
            k: text
            for k, v in stored.items()
            if NAME.match(k) and k not in ignored and (text := _sealed(v))
        }
        marked = data.get("secret_variables", [])
        # The names the user marked secret, beside those `SECRET_NAME` finds.
        self.marked: set[str] = {n for n in marked if isinstance(n, str)}
        for name, value in self.saved.items():
            self._apply(name, value)
        return bool(ignored)

    def _apply(self, name: str, value: str | None) -> None:
        places = [self.environ]
        if self.process is not None and engine_reads(name):
            places.append(self.process)
        for place in places:
            if value is None:
                place.pop(name, None)
            else:
                place[name] = value
        # The C library reads TZ once; local times follow a change only when told.
        if name == "TZ" and self.process is os.environ and hasattr(time, "tzset"):
            time.tzset()

    def _save(self) -> None:
        data = read_json(self.file)
        stored: dict[str, Any] = {**self.saved}
        for name, value in self.saved.items():
            if self.key and value is not None and self.is_secret(name) and name not in self.sealed:
                self.sealed[name] = keys.seal(self.key, name, value)
        stored.update({name: {"sealed": text} for name, text in self.sealed.items()})
        data["environment"] = dict(sorted(stored.items()))
        if self.marked:
            data["secret_variables"] = sorted(self.marked)
        else:
            data.pop("secret_variables", None)
        write_json(self.file, data)

    # ── Secrets (docs/architecture/sign-in/secrets.md#secrets) ──────────────────────

    def is_secret(self, name: str) -> bool:
        """Sealed and hidden: a name that looks secret, or one the user marked. Never one read at
        start-up, which is needed before anyone signs in."""
        return name not in STARTUP_ONLY and (bool(SECRET_NAME.search(name)) or name in self.marked)

    def locked(self, name: str) -> bool:
        """A saved secret whose value is sealed until the password is given."""
        return name in self.sealed and name not in self.saved

    def use_key(self, key: bytes | None) -> list[str]:
        """The account's data key, given at sign-in or unlocking: the secrets are opened into
        the environment, and those saved plain before (from before setup) are sealed. None
        locks them again, as a reset on disk does, and reads `settings.json` again, which the
        reset may have changed. Gives the names of secrets the key doesn't open, which are
        removed: a reset without the recovery key left them behind, and nothing opens them."""
        self.key = key
        if key is None:
            for name in set(self.saved) | set(self.sealed):
                self._apply(name, self.inherited.get(name))
            self._load()
            return []
        unopened, opened = [], []
        for name, text in list(self.sealed.items()):
            try:
                self.saved[name] = keys.unseal(key, name, text)
            except keys.WrongKey:
                unopened.append(name)
                del self.sealed[name]
                continue
            self._apply(name, self.saved[name])
            # Sealed by a rule that no longer calls it secret: saved plain from now on.
            if not self.is_secret(name):
                opened.append(name)
                del self.sealed[name]
        if (
            unopened
            or opened
            or any(
                v is not None and self.is_secret(n) and n not in self.sealed
                for n, v in self.saved.items()
            )
        ):
            self._save()
        return unopened

    def reseal(self, old: bytes, new: bytes) -> None:
        """A new data key, for a new recovery key: every secret sealed again with it, so the old
        one opens none. Those still locked are opened with the old key first."""
        if self.key != old:
            self.use_key(old)
        before = self.key, self.sealed
        self.key, self.sealed = new, {}
        try:
            self._save()
        except Exception:
            self.key, self.sealed = before
            raise

    def _may_save_secret(self, name: str) -> None:
        if self.is_secret(name) and self.key is None and self.sealing():
            raise InvalidVariable(
                "The secrets are locked: sign in, or unlock them with the password, to save {name}",
                name=name,
            )

    @staticmethod
    def check(name: str, value: str | None = None) -> None:
        if not NAME.match(name):
            raise InvalidVariable(
                "a variable name is letters, digits and underscores, and doesn't start with a digit"
            )
        if value is not None and ("\0" in value or len(value) > MAX_VALUE):
            raise InvalidVariable("the value is too long or contains a null character")

    @staticmethod
    def _system_only(name: str) -> None:
        """Refuse a change to a variable only the system's environment sets. Resetting one puts
        it back to the system's, as it always is."""
        if name in SYSTEM_ONLY:
            raise InvalidVariable(
                "{name} is set only in the system's environment (compose, or the OS), not in "
                "Preferences",
                name=name,
            )

    def describe(self, name: str) -> dict[str, Any]:
        locked = self.locked(name)
        source = (
            "system"
            if name not in self.saved and not locked
            else "removed"
            if self.saved.get(name, "") is None
            else "changed"
            if name in self.inherited
            else "added"
        )
        return {
            "name": name,
            # A locked one's system value, if any, isn't the one saved.
            "value": None if locked else self.environ.get(name),
            "source": source,
            "system": self.inherited.get(name),
            "startup": name in STARTUP_ONLY,
            "system_only": name in SYSTEM_ONLY,
            "restart": name in STARTUP_ONLY and self.environ.get(name) != self.started.get(name),
            "secret": self.is_secret(name),
            # Marked secret by the user, not by its name: the mark can be taken off.
            "marked": name in self.marked,
            "locked": locked,
        }

    def list(self) -> list[dict[str, Any]]:
        names = sorted(set(self.inherited) | set(self.saved) | set(self.sealed) | set(self.environ))
        return [self.describe(n) for n in names]

    def set(self, name: str, value: str, secret: bool | None = None) -> dict[str, Any]:
        """`secret` marks it secret, or not, when its name doesn't say so; None leaves it."""
        self.check(name, value)
        self._system_only(name)
        if secret and name in STARTUP_ONLY:
            raise InvalidVariable(
                "{name} is read at start-up, before anyone signs in: it can't be secret", name=name
            )
        marked = set(self.marked)
        if secret:
            self.marked.add(name)
        elif secret is not None:
            self.marked.discard(name)
        try:
            self._may_save_secret(name)
        except InvalidVariable:
            self.marked = marked
            raise
        self.sealed.pop(name, None)
        if self.inherited.get(name) == value:
            self.saved.pop(name, None)  # back to what the OS says: nothing to keep
        else:
            self.saved[name] = value
        self._apply(name, value)
        self._save()
        return self.describe(name)

    def remove(self, name: str) -> dict[str, Any]:
        """Unset a variable. One the OS sets stays unset (saved as removed)."""
        self.check(name)
        self._system_only(name)
        self.sealed.pop(name, None)
        if name in self.inherited:
            self.saved[name] = None
        else:
            self.saved.pop(name, None)
        self._apply(name, None)
        self._save()
        return self.describe(name)

    def reset(self, name: str) -> dict[str, Any]:
        """Forget JIG's change: back to the OS's value, or unset if the OS has none. A mark as
        secret is forgotten too."""
        self.check(name)
        self.saved.pop(name, None)
        self.sealed.pop(name, None)
        self.marked.discard(name)
        self._apply(name, self.inherited.get(name))
        self._save()
        return self.describe(name)

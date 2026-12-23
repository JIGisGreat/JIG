"""The key file for unattended restarts (docs/architecture/sign-in/secrets.md#secrets):
`JIG_KEY_FILE`, from the system's environment alone, names a file holding the recovery key, a Docker
secret say, and the engine unlocks the secrets from it at start, before automations run."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .account import Account

VARIABLE = "JIG_KEY_FILE"
# A recovery key is 39 characters with its dashes; anything much longer isn't one.
MAX_SIZE = 1024


def named(environ: Mapping[str, str]) -> str | None:
    return environ.get(VARIABLE, "").strip() or None


def unlock(account: Account, environ: Mapping[str, str]) -> tuple[bool, str] | None:
    """Unlock from the key file, if one is named: whether it did, and what to log. None with no
    key file. A file that can't be read or doesn't hold the key leaves the secrets locked until
    someone signs in; it doesn't stop JIG starting."""
    name = named(environ)
    if name is None:
        return None
    if not account.exists:
        return False, (
            f"{VARIABLE} is set, but there's no account yet: once it's set up, put its recovery "
            "key in that file"
        )
    locked = "The secrets stay locked until someone signs in"
    try:
        with Path(name).expanduser().open("rb") as f:
            text = f.read(MAX_SIZE + 1)
    except OSError as e:
        return False, f"The key file ({VARIABLE}) couldn't be read: {e.strerror or e}. {locked}"
    if len(text) > MAX_SIZE:
        return False, f"The key file ({VARIABLE}) is too big to hold a recovery key. {locked}"
    if not account.unlock_with_recovery_key(text.decode("utf-8", "replace")):
        return False, (
            f"The key file ({VARIABLE}) doesn't hold this account's recovery key. {locked}"
        )
    return True, f"The secrets were unlocked with the key file ({VARIABLE})"

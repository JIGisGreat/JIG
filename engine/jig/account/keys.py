"""The account's keys (docs/architecture/sign-in/account.md#the-account): the password's scrypt hash
and the key it wraps the data key with, from one derivation; the recovery codes, hashed the same
way; and the recovery key, the data key's second wrap."""

from __future__ import annotations

import base64
import hmac
import os
import re
import secrets
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from ..messages import Said

# scrypt's cost as a power of 2: N = 2¹⁷, r = 8, 128 MiB and a fraction of a second for each
# password tried. Tests lower it.
WORK_FACTOR = 17
MIN_PASSWORD = 8
MAX_PASSWORD = 256
RECOVERY_CODES = 10
# Crockford's base32: no I, L, O or U, so a key read aloud or copied by hand has fewer slips.
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
RECOVERY_KEY = 32  # characters, 160 bits
RECOVERY_CODE = 10  # characters, 50 bits each


class WrongKey(Said, ValueError):
    """A key that doesn't unwrap the data key."""


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _unb64(text: str) -> bytes:
    return base64.b64decode(text)


def _hkdf(key: bytes, info: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(key)


def check_password(password: str) -> None:
    """At least 8 characters and at most 256, with no other rules, as NIST's guidance has it."""
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"A password is at least {MIN_PASSWORD} characters")
    if len(password) > MAX_PASSWORD:
        raise ValueError(f"A password is at most {MAX_PASSWORD} characters")


@dataclass(frozen=True)
class Derived:
    """What a password (or a recovery code) and its salt give: the hash kept to check it, and
    the key it wraps the data key with, never kept."""

    check: bytes
    key: bytes


def derive(secret: str, salt: bytes, work_factor: int = 0) -> Derived:
    """One slow scrypt, split by HKDF into the check and the key."""
    n = 1 << (work_factor or WORK_FACTOR)
    root = Scrypt(salt=salt, length=32, n=n, r=8, p=1).derive(secret.encode())
    return Derived(_hkdf(root, b"jig password check"), _hkdf(root, b"jig password key"))


def hash_password(password: str) -> tuple[dict, bytes]:
    """A new salt and hash for the password, as `account.json` keeps them, and its key."""
    salt = os.urandom(16)
    work = WORK_FACTOR
    d = derive(password, salt, work)
    return {"salt": _b64(salt), "hash": _b64(d.check), "work_factor": work}, d.key


def verify_password(stored: dict, password: str) -> bytes | None:
    """The password's key if it matches the kept hash, else None. One longer than any password
    can be is refused before scrypt, which would otherwise hash whatever length it's sent."""
    if len(password) > MAX_PASSWORD:
        return None
    d = derive(password, _unb64(stored["salt"]), int(stored.get("work_factor", WORK_FACTOR)))
    return d.key if hmac.compare_digest(d.check, _unb64(stored["hash"])) else None


# ── The data key and its wraps ───────────────────────────────────────────────


def new_data_key() -> bytes:
    return os.urandom(32)


def wrap(key: bytes, data_key: bytes) -> str:
    nonce = os.urandom(12)
    return _b64(nonce + ChaCha20Poly1305(key).encrypt(nonce, data_key, b"jig data key"))


def unwrap(key: bytes, wrapped: str) -> bytes:
    raw = _unb64(wrapped)
    try:
        return ChaCha20Poly1305(key).decrypt(raw[:12], raw[12:], b"jig data key")
    except InvalidTag:
        raise WrongKey("The key doesn't open the data key") from None


# ── Secrets sealed with the data key (docs/architecture/sign-in/secrets.md#secrets) ──


def _secret_ad(name: str) -> bytes:
    # The variable's name, so a value can't be moved to another name.
    return b"jig secret " + name.encode()


def seal(data_key: bytes, name: str, value: str) -> str:
    nonce = os.urandom(12)
    return _b64(nonce + ChaCha20Poly1305(data_key).encrypt(nonce, value.encode(), _secret_ad(name)))


def unseal(data_key: bytes, name: str, sealed: str) -> str:
    try:
        raw = _unb64(sealed)
        return ChaCha20Poly1305(data_key).decrypt(raw[:12], raw[12:], _secret_ad(name)).decode()
    except (InvalidTag, ValueError):
        raise WrongKey("The data key doesn't open {name}", name=name) from None


# ── Recovery ─────────────────────────────────────────────────────────────────


def random_code(n: int) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


def plain(text: str) -> str:
    """Typed as shown or not: any case, spaces and dashes ignored, and Crockford's look-alikes
    read as the digits they stand for."""
    text = re.sub(r"[\s-]", "", text.upper())
    return text.translate(str.maketrans("ILO", "110"))


def new_recovery_key() -> str:
    """32 characters in groups of four."""
    raw = random_code(RECOVERY_KEY)
    return "-".join(raw[i : i + 4] for i in range(0, RECOVERY_KEY, 4))


def recovery_key_wrap(recovery_key: str) -> bytes:
    """The key the recovery key wraps the data key with. The recovery key is random, 160 bits,
    so it needs no slow step."""
    typed = plain(recovery_key)
    if len(typed) != RECOVERY_KEY or any(c not in ALPHABET for c in typed):
        raise WrongKey("That isn't a recovery key: it's 32 letters and digits")
    return _hkdf(typed.encode(), b"jig recovery key")


def new_recovery_codes() -> tuple[list[str], dict]:
    """Ten codes to show once, and what `account.json` keeps: one salt for all, so a code typed
    is hashed once and compared with each."""
    codes = [random_code(RECOVERY_CODE) for _ in range(RECOVERY_CODES)]
    salt = os.urandom(16)
    work = WORK_FACTOR
    hashes_ = [_b64(derive(c, salt, work).check) for c in codes]
    shown = [f"{c[:5]}-{c[5:]}" for c in codes]
    return shown, {"salt": _b64(salt), "hashes": hashes_, "work_factor": work}


def recovery_code_index(stored: dict, code: str) -> int | None:
    """Which kept code this one is, or None."""
    typed = plain(code)
    if len(typed) != RECOVERY_CODE or not stored.get("hashes"):
        return None
    check = derive(typed, _unb64(stored["salt"]), int(stored.get("work_factor", WORK_FACTOR)))
    found = None
    for i, h in enumerate(stored["hashes"]):
        # Every one compared, so the time doesn't say which matched.
        if hmac.compare_digest(check.check, _unb64(h)) and found is None:
            found = i
    return found

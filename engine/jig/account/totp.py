"""Codes from an authenticator app (TOTP, RFC 6238): six digits, a 30-second step, HMAC-SHA1, as
every authenticator app makes them (docs/architecture/sign-in/signing-in.md#signing-in)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import struct
import time
from urllib.parse import quote, urlencode

STEP = 30
DIGITS = 6
SEED = 20  # bytes, RFC 4226's recommended length
ISSUER = "JIG"


def new_seed() -> bytes:
    return os.urandom(SEED)


def as_text(seed: bytes) -> str:
    """The seed as an authenticator app takes it typed in: base32, in groups of four."""
    raw = base64.b32encode(seed).decode().rstrip("=")
    return " ".join(raw[i : i + 4] for i in range(0, len(raw), 4))


def link(seed: bytes, username: str) -> str:
    """The `otpauth://` link a QR code carries."""
    secret = base64.b32encode(seed).decode().rstrip("=")
    label = quote(f"{ISSUER}:{username}")
    query = urlencode({"secret": secret, "issuer": ISSUER, "digits": DIGITS, "period": STEP})
    return f"otpauth://totp/{label}?{query}"


def step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // STEP)


def code_at(seed: bytes, n: int) -> str:
    digest = hmac.new(seed, struct.pack(">Q", n), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**DIGITS).zfill(DIGITS)


def is_code(text: str) -> bool:
    return bool(re.fullmatch(rf"\d{{{DIGITS}}}", re.sub(r"\s", "", text)))


def matching_step(seed: bytes, code: str, last: int, now: float | None = None) -> int | None:
    """The step the code is from, allowing one either side for a clock that's a little off, if
    it's after `last` (so each code works once); else None."""
    code = re.sub(r"\s", "", code)
    if not is_code(code):
        return None
    current = step(now)
    found = None
    for n in (current - 1, current, current + 1):
        # Each compared, so the time doesn't say which matched.
        if hmac.compare_digest(code_at(seed, n), code) and n > last and found is None:
            found = n
    return found

"""Encryption with a passphrase in the age format (https://age-encryption.org/v1), so a file JIG
encrypts opens with `age -d` or `rage -d` too, and theirs open here
(docs/editors/file-browser/README.md# encryption).

Only age's passphrase recipient, `scrypt`: a random file key, wrapped with a key scrypt makes from
the passphrase, and the contents in 64 KiB chunks, each sealed with ChaCha20-Poly1305, so a change
anywhere is found and nothing comes out of a file that was changed or a wrong passphrase."""

import base64
import hashlib
import hmac
import io
import os
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .messages import Said

VERSION = b"age-encryption.org/v1"
# scrypt's cost as a power of 2, age's own default: about a second and 256 MiB to try each
# passphrase. Tests lower it.
WORK_FACTOR = 18
# The most a file may ask for: age's limit, so a file can't make decrypting take minutes.
MAX_WORK_FACTOR = 22
CHUNK = 64 * 1024
TAG = 16
# `age -a` writes a file as text, its bytes in base64 between these lines.
ARMOUR_BEGIN = b"-----BEGIN AGE ENCRYPTED FILE-----"
ARMOUR_END = b"-----END AGE ENCRYPTED FILE-----"


class AgeError(Said, ValueError):
    """A file that isn't age's, a wrong passphrase, or one that was changed."""


class WrongPassphrase(AgeError):
    pass


def _b64(data: bytes) -> bytes:
    return base64.b64encode(data).rstrip(b"=")


def _unb64(text: bytes) -> bytes:
    """age's base64: no padding, and canonical, so a file has one way to be written."""
    try:
        data = base64.b64decode(text + b"=" * (-len(text) % 4), validate=True)
    except ValueError:
        raise AgeError("The file isn't encrypted with age: its header is damaged") from None
    if _b64(data) != text:
        raise AgeError("The file isn't encrypted with age: its header is damaged")
    return data


def _hkdf(key: bytes, salt: bytes, info: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=info).derive(key)


def _scrypt(passphrase: str, salt: bytes, work_factor: int) -> bytes:
    return Scrypt(
        salt=b"age-encryption.org/v1/scrypt" + salt, length=32, n=1 << work_factor, r=8, p=1
    ).derive(passphrase.encode())


def _nonce(counter: int, last: bool) -> bytes:
    return counter.to_bytes(11, "big") + (b"\x01" if last else b"\x00")


def _check(passphrase: str) -> None:
    if not passphrase:
        raise ValueError("Passphrase is empty")


def encrypt(src: BinaryIO, dst: BinaryIO, passphrase: str, work_factor: int = 0) -> None:
    """What `src` holds, encrypted with a passphrase, written to `dst`."""
    _check(passphrase)
    work_factor = work_factor or WORK_FACTOR
    file_key, salt = os.urandom(16), os.urandom(16)
    wrapped = ChaCha20Poly1305(_scrypt(passphrase, salt, work_factor)).encrypt(
        bytes(12), file_key, None
    )
    header = b"%s\n-> scrypt %s %d\n%s\n---" % (VERSION, _b64(salt), work_factor, _b64(wrapped))
    mac = hmac.new(_hkdf(file_key, b"", b"header"), header, hashlib.sha256).digest()
    nonce = os.urandom(16)
    dst.write(header + b" " + _b64(mac) + b"\n" + nonce)
    seal = ChaCha20Poly1305(_hkdf(file_key, nonce, b"payload"))
    # A chunk is the last only once the next read comes back empty; an empty file is one empty
    # chunk.
    chunk, counter = src.read(CHUNK), 0
    while True:
        following = src.read(CHUNK) if len(chunk) == CHUNK else b""
        dst.write(seal.encrypt(_nonce(counter, not following), chunk, None))
        if not following:
            return
        chunk, counter = following, counter + 1


def _line(src: BinaryIO) -> bytes:
    line = src.readline(256)
    if not line.endswith(b"\n"):
        raise AgeError("The file isn't encrypted with age: its header is damaged")
    return line[:-1]


def _dearmour(src: BinaryIO) -> BinaryIO:
    """The bytes of a file `age -a` wrote, read after its first line: base64 in lines of 64."""
    lines = src.read().strip().split(b"\n")
    if not lines or lines[-1].strip() != ARMOUR_END:
        raise AgeError("The file was cut short: it has no END line")
    body = [line.rstrip(b"\r") for line in lines[:-1]]
    if any(len(line) > 64 for line in body) or any(len(line) != 64 for line in body[:-1]):
        raise AgeError("The file isn't encrypted with age: its text is damaged")
    try:
        return io.BytesIO(base64.b64decode(b"".join(body), validate=True))
    except ValueError:
        raise AgeError("The file isn't encrypted with age: its text is damaged") from None


def decrypt(src: BinaryIO, dst: BinaryIO, passphrase: str) -> None:
    """A file encrypted with a passphrase, decrypted from `src` into `dst`. Fails on a wrong
    passphrase or a changed file; a change after the start fails partway, so write `dst` where
    it can be thrown away."""
    _check(passphrase)
    first = _line(src)
    if first.strip() == ARMOUR_BEGIN:
        src = _dearmour(src)
        first = _line(src)
    if first != VERSION:
        raise AgeError("The file isn't encrypted with age")
    stanza = _line(src)
    parts = stanza.split(b" ")
    if parts[:2] != [b"->", b"scrypt"]:
        raise AgeError(
            "The file is encrypted for a key rather than a passphrase, which JIG can't decrypt"
        )
    if len(parts) != 4 or not parts[3].isdigit() or parts[3].startswith(b"0"):
        raise AgeError("The file isn't encrypted with age: its header is damaged")
    salt, work_factor = _unb64(parts[2]), int(parts[3])
    body = _line(src)
    if len(salt) != 16 or len(body) >= 64 or len(_unb64(body)) != 32:
        raise AgeError("The file isn't encrypted with age: its header is damaged")
    if work_factor > MAX_WORK_FACTOR:
        raise AgeError(
            "The file asks for a work factor of {work_factor}, more than {most}, which would take "
            "too long to try",
            work_factor=work_factor,
            most=MAX_WORK_FACTOR,
        )
    end = _line(src)
    if not end.startswith(b"--- "):
        raise AgeError("The file is encrypted for more than a passphrase, which age doesn't allow")
    header = b"%s\n%s\n%s\n---" % (VERSION, stanza, body)
    try:
        file_key = ChaCha20Poly1305(_scrypt(passphrase, salt, work_factor)).decrypt(
            bytes(12), _unb64(body), None
        )
    except InvalidTag:
        raise WrongPassphrase("The passphrase is wrong") from None
    mac = hmac.new(_hkdf(file_key, b"", b"header"), header, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, _unb64(end[4:])):
        raise AgeError("The file was changed after it was encrypted: its header doesn't match")
    nonce = src.read(16)
    if len(nonce) != 16:
        raise AgeError("The file was cut short")
    seal = ChaCha20Poly1305(_hkdf(file_key, nonce, b"payload"))
    chunk, counter = src.read(CHUNK + TAG), 0
    while True:
        following = src.read(CHUNK + TAG) if len(chunk) == CHUNK + TAG else b""
        last = not following
        if len(chunk) < TAG or (last and counter and len(chunk) == TAG):
            raise AgeError("The file was cut short")
        try:
            dst.write(seal.decrypt(_nonce(counter, last), chunk, None))
        except InvalidTag:
            raise AgeError("The file was changed after it was encrypted, or cut short") from None
        if last:
            return
        chunk, counter = following, counter + 1

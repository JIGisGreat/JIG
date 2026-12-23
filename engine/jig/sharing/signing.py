"""Signed packages (docs/library/sharing/signing.md#signing): OpenSSH's own signatures, SSHSIG
(PROTOCOL.sshsig, what `ssh-keygen -Y sign` makes), over the list of every entry's SHA-256 that
a package carries beside its manifest, made and checked with `cryptography`.

What's signed is `signature/SHA256SUMS`, written as `sha256sum` writes it (the hash, two spaces
and the path, a line each in path order), its manifest's line too; the signature is
`signature/SHA256SUMS.sig`, armoured as `ssh-keygen` armours one, under the namespace
`jig-package`, so a signature made for anything else (a Git commit, a file) never passes for a
package's. Ed25519 and RSA (rsa-sha2-512) sign; ECDSA is checked too, but not made here, since
its signatures differ each time and a package must be the same bytes each time. Nothing here
keeps or logs a private half: a `Signer` holds the key it was given, in memory, for one export."""

from __future__ import annotations

import base64
import hashlib
import struct
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

from ..messages import Said
from ..ssh.keys import fingerprint as key_fingerprint
from .zips import MANIFEST, SIGNATURE, SUMS, Zip, sound

NAMESPACE = "jig-package"
MAGIC = b"SSHSIG"
VERSION = 1
HASH = "sha512"
BEGIN = "-----BEGIN SSH SIGNATURE-----"
END = "-----END SSH SIGNATURE-----"
# ssh-keygen wraps the armour's base64 at 70 columns.
WRAP = 70
# The hashes a signature may name, and an ECDSA key's by its curve, as OpenSSH has them.
DIGESTS = {"sha512": hashlib.sha512, "sha256": hashlib.sha256}
CURVE_HASHES = {
    "ecdsa-sha2-nistp256": hashes.SHA256,
    "ecdsa-sha2-nistp384": hashes.SHA384,
    "ecdsa-sha2-nistp521": hashes.SHA512,
}


class SignatureBroken(Said, ValueError):
    """A package's signature, or its list, doesn't hold: what's in it isn't what was signed."""


class CantSign(Said, ValueError):
    """A key that can't sign a package."""


def _string(data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + data


class _Reader:
    """SSH's wire format read: uint32s and length-prefixed strings."""

    def __init__(self, data: bytes) -> None:
        self.data, self.at = data, 0

    def take(self, n: int) -> bytes:
        if n < 0 or self.at + n > len(self.data):
            raise SignatureBroken("the signature is cut short")
        out = self.data[self.at : self.at + n]
        self.at += n
        return out

    def u32(self) -> int:
        return struct.unpack(">I", self.take(4))[0]

    def string(self) -> bytes:
        return self.take(self.u32())

    def end(self) -> None:
        if self.at != len(self.data):
            raise SignatureBroken("the signature has more in it than a signature holds")


def signed_data(namespace: str, algorithm: str, digest: bytes) -> bytes:
    """What the key signs: the magic, the namespace, an empty reserved string, the hash's name
    and the message's hash (PROTOCOL.sshsig's "signed data")."""
    return (
        MAGIC
        + _string(namespace.encode())
        + _string(b"")
        + _string(algorithm.encode())
        + _string(digest)
    )


def armour(blob: bytes) -> bytes:
    text = base64.b64encode(blob).decode()
    lines = [text[i : i + WRAP] for i in range(0, len(text), WRAP)]
    return ("\n".join([BEGIN, *lines, END]) + "\n").encode()


def unarmoured(data: bytes) -> bytes:
    try:
        text = data.decode("ascii").strip()
    except UnicodeDecodeError as e:
        raise SignatureBroken("the signature isn't an SSH signature") from e
    if not text.startswith(BEGIN) or not text.endswith(END):
        raise SignatureBroken("the signature isn't an SSH signature")
    body = "".join(text[len(BEGIN) : -len(END)].split())
    try:
        return base64.b64decode(body, validate=True)
    except ValueError as e:
        raise SignatureBroken("the signature isn't an SSH signature") from e


def _blob(public: ed25519.Ed25519PublicKey | rsa.RSAPublicKey) -> bytes:
    line = public.public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH).decode()
    return base64.b64decode(line.split()[1])


class Signer:
    """A private key, from OpenSSH's text, ready to sign a package's list. Ed25519's signatures
    are the same for the same message, and so are RSA's (PKCS#1 v1.5), so a package signed
    twice is the same bytes; ECDSA's aren't, so it's refused."""

    def __init__(self, private: str) -> None:
        try:
            key = ser.load_ssh_private_key(private.encode(), None)
        except (ValueError, TypeError, UnsupportedAlgorithm) as e:
            raise CantSign("That SSH key can't sign: its private half couldn't be read") from e
        if isinstance(key, ec.EllipticCurvePrivateKey):
            raise CantSign(
                "An ECDSA key's signature differs each time, so the package wouldn't be the same "
                "bytes each time: sign with an Ed25519 or RSA key"
            )
        if not isinstance(key, ed25519.Ed25519PrivateKey | rsa.RSAPrivateKey):
            raise CantSign("Only Ed25519 and RSA keys sign packages")
        self._key = key
        self.public = _blob(key.public_key())
        line = key.public_key().public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH)
        self.fingerprint = key_fingerprint(line.decode())

    def sign(self, message: bytes, namespace: str = NAMESPACE) -> bytes:
        """`message` signed, as `ssh-keygen -Y sign -n <namespace>` armours it."""
        data = signed_data(namespace, HASH, DIGESTS[HASH](message).digest())
        if isinstance(self._key, ed25519.Ed25519PrivateKey):
            signature = _string(b"ssh-ed25519") + _string(self._key.sign(data))
        else:
            raw = self._key.sign(data, padding.PKCS1v15(), hashes.SHA512())
            signature = _string(b"rsa-sha2-512") + _string(raw)
        blob = (
            MAGIC
            + struct.pack(">I", VERSION)
            + _string(self.public)
            + _string(namespace.encode())
            + _string(b"")
            + _string(HASH.encode())
            + _string(signature)
        )
        return armour(blob)


@dataclass(frozen=True)
class Checked:
    """Who signed: the public half as a line without a comment (`ssh-ed25519 AAAA…`), its type
    and its fingerprint, as `ssh-keygen -l` prints it."""

    public: str
    type: str
    fingerprint: str


def _verify(blob: bytes, algorithm: bytes, raw: bytes, data: bytes) -> str:
    """Check `raw`, a signature of `algorithm`, over `data` by the key in `blob`: the key's
    type."""
    kind = _Reader(blob).string().decode("ascii", "replace")
    try:
        key = ser.load_ssh_public_key(f"{kind} {base64.b64encode(blob).decode()}".encode())
    except (ValueError, UnsupportedAlgorithm) as e:
        raise SignatureBroken("its key isn't one JIG can check") from e
    try:
        if isinstance(key, ed25519.Ed25519PublicKey) and algorithm == b"ssh-ed25519":
            key.verify(raw, data)
        elif isinstance(key, rsa.RSAPublicKey) and algorithm in (b"rsa-sha2-512", b"rsa-sha2-256"):
            hashed = hashes.SHA512() if algorithm == b"rsa-sha2-512" else hashes.SHA256()
            key.verify(raw, data, padding.PKCS1v15(), hashed)
        elif isinstance(key, ec.EllipticCurvePublicKey) and algorithm.decode() == kind:
            r = _Reader(raw)
            rs = (int.from_bytes(r.string(), "big", signed=True) for _ in range(2))
            der = encode_dss_signature(next(rs), next(rs))
            key.verify(der, data, ec.ECDSA(CURVE_HASHES[kind]()))
        else:
            raise SignatureBroken(
                "its key is signed with {algorithm}, which JIG doesn't take",
                algorithm=algorithm.decode("ascii", "replace"),
            )
    except (InvalidSignature, KeyError) as e:
        raise SignatureBroken("the signature doesn't match what it signs") from e
    return kind


def check(signature: bytes, message: bytes, namespace: str = NAMESPACE) -> Checked:
    """Who signed `message`, its signature checked: SignatureBroken when it doesn't hold, was
    made for another namespace, or isn't an SSH signature."""
    r = _Reader(unarmoured(signature))
    if r.take(len(MAGIC)) != MAGIC or r.u32() != VERSION:
        raise SignatureBroken("the signature isn't an SSH signature JIG reads")
    blob, ns, _reserved, algorithm = r.string(), r.string(), r.string(), r.string()
    sig = r.string()
    r.end()
    if ns != namespace.encode():
        raise SignatureBroken(
            "it was signed for {namespace}, not for a JIG package",
            namespace=repr(ns.decode("utf-8", "replace")),
        )
    name = algorithm.decode("ascii", "replace")
    if name not in DIGESTS:
        raise SignatureBroken("it was signed over a {hash} hash, which JIG doesn't take", hash=name)
    data = signed_data(namespace, name, DIGESTS[name](message).digest())
    s = _Reader(sig)
    kind = _verify(blob, s.string(), s.string(), data)
    s.end()
    public = f"{kind} {base64.b64encode(blob).decode()}"
    return Checked(public, kind, key_fingerprint(public))


def read_sums(data: bytes) -> dict[str, str]:
    """A package's list, each path's SHA-256: lines as `sha256sum` writes them, in path order,
    each path once."""
    try:
        text = data.decode()
    except UnicodeDecodeError as e:
        raise SignatureBroken("its list of hashes isn't readable") from e
    out: dict[str, str] = {}
    last = ""
    if not text.endswith("\n"):
        raise SignatureBroken("its list of hashes isn't readable")
    for line in text.split("\n")[:-1]:
        sha, sep, path = line.partition("  ")
        if not sep or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise SignatureBroken("its list of hashes isn't readable")
        if not sound(path) or path in out or path <= last:
            raise SignatureBroken("its list of hashes isn't readable")
        out[path], last = sha, path
    return out


def checked_zip(z: Zip) -> Checked | None:
    """Who signed a package's zip, everything in it checked against the list they signed: None
    when it has no signature. SignatureBroken when the signature doesn't hold, or an entry has
    been changed, added or taken out since it was signed, or the manifest's version says it's
    signed and it isn't (its signature taken out: the manifest it covers is as it was)."""
    sums, signature = (z.signature_part(n) for n in SIGNATURE)
    if sums is None and signature is None and not z.signed:
        return None
    if sums is None or signature is None:
        missing = SUMS if sums is None else SIGNATURE[1]
        raise SignatureBroken("it's signed, but {name} isn't in it", name=missing)
    who = check(signature, sums)
    listed = read_sums(sums)
    there = [MANIFEST, *z.names()]
    if extra := sorted(set(there) - set(listed)):
        raise SignatureBroken("{name} was added since it was signed", name=repr(extra[0]))
    if gone := sorted(set(listed) - set(there)):
        raise SignatureBroken("{name} was taken out since it was signed", name=repr(gone[0]))
    for name in sorted(there):
        if z.hashed(name) != listed[name]:
            raise SignatureBroken("{name} was changed since it was signed", name=repr(name))
    return who

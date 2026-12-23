"""SSH key pairs made and read with `cryptography`
(docs/architecture/ssh-keys/keys.md#making-and-importing): the private half as OpenSSH's own text,
the public half as an `authorized_keys` line and its fingerprint as `ssh-keygen -l` prints it.
Nothing here keeps or logs a private half."""

from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass
from typing import Literal

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa

from ..messages import Said

type KeyType = Literal["ed25519", "rsa", "ecdsa"]
# What Create SSH Key makes: Ed25519 by default, RSA 4096 for servers without it.
MADE: tuple[KeyType, ...] = ("ed25519", "rsa")
RSA_BITS = 4096
# Smaller RSA keys are refused on import, as OpenSSH refuses them.
RSA_LEAST = 2048
# Pasted text past this isn't a key.
MOST = 64 * 1024

type Private = ed25519.Ed25519PrivateKey | rsa.RSAPrivateKey | ec.EllipticCurvePrivateKey


class InvalidKey(Said, ValueError):
    """A key that can't be made or read, or a field it can't hold."""


class NeedsPassphrase(InvalidKey):
    """The key is protected by a passphrase, and none was given."""


class WrongPassphrase(InvalidKey):
    """The passphrase given doesn't open the key."""


@dataclass(frozen=True)
class Pair:
    """A key pair: its type, the private half as OpenSSH's text (sealed as it's kept), the public
    half's line without a comment, and its fingerprint."""

    type: KeyType
    private: str
    public: str
    fingerprint: str
    bits: int


def make(type: str = "ed25519") -> Pair:
    """A new key pair: Ed25519, or RSA of 4096 bits."""
    if type == "ed25519":
        return _pair(ed25519.Ed25519PrivateKey.generate())
    if type == "rsa":
        return _pair(rsa.generate_private_key(public_exponent=65537, key_size=RSA_BITS))
    raise InvalidKey("A key made here is ed25519 or rsa, not {type}", type=type)


# The ECDSA curves OpenSSH takes: nistp256, nistp384 and nistp521.
CURVES = (ec.SECP256R1, ec.SECP384R1, ec.SECP521R1)


def read(text: str, passphrase: str = "") -> Pair:
    """A private key from OpenSSH's text or PEM (PKCS#1, PKCS#8 or SEC 1), opened with
    `passphrase` when it has one; the passphrase isn't kept."""
    text = text.strip()
    if not text:
        raise InvalidKey("There's no key: paste a private key's text, or give its file")
    if len(text) > MOST:
        raise InvalidKey("That's too long to be a private key")
    if "PRIVATE KEY" not in text:
        if text.startswith(("ssh-", "ecdsa-")):
            raise InvalidKey(
                "That's a public key: import the private half, which begins with -----BEGIN"
            )
        raise InvalidKey("That isn't a private key: it begins with -----BEGIN … PRIVATE KEY-----")
    data = text.encode() + b"\n"
    secret = passphrase.encode() if passphrase else None
    openssh = "BEGIN OPENSSH PRIVATE KEY" in text
    try:
        loaded = (
            ser.load_ssh_private_key(data, secret)
            if openssh
            else ser.load_pem_private_key(data, secret)
        )
    except TypeError as e:
        # Encrypted and no passphrase given, or a passphrase given to a key without one.
        if secret is None:
            raise NeedsPassphrase("The key is protected by a passphrase: give it to import") from e
        loaded = (
            ser.load_ssh_private_key(data, None)
            if openssh
            else ser.load_pem_private_key(data, None)
        )
    except UnsupportedAlgorithm as e:
        raise InvalidKey("That kind of key isn't one JIG can keep") from e
    except ValueError as e:
        # PEM says its passphrase is wrong; OpenSSH's format (opened through bcrypt) finds its
        # check numbers don't match.
        said = str(e).lower()
        if secret is not None and any(w in said for w in ("password", "decrypt", "checksum")):
            raise WrongPassphrase("The passphrase doesn't open the key") from e
        raise InvalidKey("That private key couldn't be read") from e
    if not isinstance(
        loaded, ed25519.Ed25519PrivateKey | rsa.RSAPrivateKey | ec.EllipticCurvePrivateKey
    ):
        raise InvalidKey("JIG keeps Ed25519, RSA and ECDSA keys, not that kind")
    if isinstance(loaded, ec.EllipticCurvePrivateKey) and not isinstance(loaded.curve, CURVES):
        raise InvalidKey(
            "An ECDSA key on the curve {curve} isn't one OpenSSH takes: it takes nistp256, "
            "nistp384 and nistp521",
            curve=loaded.curve.name,
        )
    if isinstance(loaded, rsa.RSAPrivateKey) and loaded.key_size < RSA_LEAST:
        raise InvalidKey(
            "An RSA key of {bits} bits is too weak: OpenSSH asks for {least} or more",
            bits=loaded.key_size,
            least=RSA_LEAST,
        )
    return _pair(loaded)


def fingerprint(public: str) -> str:
    """`SHA256:…`, as `ssh-keygen -l` prints it: the key's blob hashed, in base64 without its
    padding."""
    blob = base64.b64decode(public.split()[1])
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")


def line(public: str, comment: str) -> str:
    """The public half as an `authorized_keys` line, with its comment."""
    return f"{public} {comment}".strip() if comment else public


def _pair(key: Private) -> Pair:
    private = key.private_bytes(
        ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.NoEncryption()
    ).decode()
    public = key.public_key().public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH).decode()
    kind: KeyType
    if isinstance(key, ed25519.Ed25519PrivateKey):
        kind, bits = "ed25519", 256
    elif isinstance(key, rsa.RSAPrivateKey):
        kind, bits = "rsa", key.key_size
    else:
        kind, bits = "ecdsa", key.curve.key_size
    return Pair(kind, private, public, fingerprint(public), bits)

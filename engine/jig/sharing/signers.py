"""The keys whose packages JIG trusts (docs/library/sharing/signing.md#trusted-signers):
`trusted_signers` in the config folder, beside `known_hosts`, mode 0600, in OpenSSH's own
allowed_signers format, so `ssh-keygen -Y verify -f trusted_signers` reads it too. A line each:

    "Ada Lovelace" namespaces="jig-package" ssh-ed25519 AAAAC3Nza… added:2026-11-28T10:04:11+00:00

The name is the principal, quoted so it can have spaces; the namespace keeps the key to
packages; when it was added is after the key, which ssh-keygen skips, as known_hosts' is. A key
is trusted once, under one name. Adding is the user's alone: `operations/signing.trust_signer`,
never an `Operations` method."""

from __future__ import annotations

import base64
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa

from ..messages import Said
from ..ssh.keys import CURVES, RSA_LEAST, fingerprint
from ..storage import write_atomic
from .signing import NAMESPACE

HEADER = (
    "# The keys whose packages JIG trusts, kept by JIG "
    "(docs/library/sharing/signing.md#trusted-signers): add and remove them through JIG.\n"
)
OPTIONS = f'namespaces="{NAMESPACE}"'
NAME_MOST = 120
# What a name can't hold: a principal's list and patterns, and the quotes around it.
NOT_IN_NAME = set('"\\,*?!')


class InvalidSigner(Said, ValueError):
    """A public key or a name that can't be trusted."""


@dataclass(frozen=True)
class TrustedSigner:
    name: str
    type: str
    key: str
    fingerprint: str
    added: str = ""

    @property
    def public(self) -> str:
        return f"{self.type} {self.key}"

    def line(self) -> str:
        when = f" added:{self.added}" if self.added else ""
        return f'"{self.name}" {OPTIONS} {self.type} {self.key}{when}'


def checked_name(name: str) -> str:
    name = " ".join(name.split())
    if not name:
        raise InvalidSigner("A trusted signer needs a name: who the key is")
    if len(name) > NAME_MOST:
        raise InvalidSigner("A signer's name is at most {most} characters", most=NAME_MOST)
    if any(c in NOT_IN_NAME or not c.isprintable() for c in name):
        raise InvalidSigner("A signer's name can't have quotes, commas, backslashes, * ? or !")
    return name


def public_key(text: str) -> tuple[str, str, str]:
    """A public key's line (`ssh-ed25519 AAAA… comment`): its type, its base64 and its comment,
    checked: Ed25519, RSA of 2048 bits or more, or ECDSA on a curve OpenSSH takes."""
    parts = text.strip().split(maxsplit=2)
    if len(parts) < 2 or "\n" in text.strip():
        raise InvalidSigner(
            "That isn't a public key: give its line, such as ssh-ed25519 AAAA… you@laptop"
        )
    try:
        key = ser.load_ssh_public_key(f"{parts[0]} {parts[1]}".encode())
        base64.b64decode(parts[1], validate=True)
    except (ValueError, UnsupportedAlgorithm) as e:
        raise InvalidSigner("That public key couldn't be read") from e
    if isinstance(key, rsa.RSAPublicKey) and key.key_size < RSA_LEAST:
        raise InvalidSigner("An RSA key under {least} bits is too weak", least=RSA_LEAST)
    if isinstance(key, ec.EllipticCurvePublicKey) and not isinstance(key.curve, CURVES):
        raise InvalidSigner("That ECDSA key's curve isn't one OpenSSH takes")
    if not isinstance(key, ed25519.Ed25519PublicKey | rsa.RSAPublicKey | ec.EllipticCurvePublicKey):
        raise InvalidSigner("JIG trusts Ed25519, RSA and ECDSA keys, not that kind")
    return parts[0], parts[1], parts[2].strip() if len(parts) > 2 else ""


def parse(line: str) -> TrustedSigner | None:
    """A line of the file, or None for one JIG didn't write (a comment, or one by hand)."""
    line = line.strip()
    if not line.startswith('"'):
        return None
    end = line.find('"', 1)
    rest = line[end + 1 :].split() if end > 0 else []
    if len(rest) < 3 or rest[0] != OPTIONS:
        return None
    try:
        name = checked_name(line[1:end])
        kind, key, _ = public_key(f"{rest[1]} {rest[2]}")
    except InvalidSigner:
        return None
    added = rest[3][len("added:") :] if len(rest) > 3 and rest[3].startswith("added:") else ""
    return TrustedSigner(name, kind, key, fingerprint(f"{kind} {key}"), added)


class TrustedSigners:
    def __init__(self, file: Path):
        self.file = file
        self._lock = threading.RLock()

    def items(self) -> list[TrustedSigner]:
        try:
            text = self.file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        out: list[TrustedSigner] = []
        for line in text.splitlines():
            found = parse(line)
            if found is not None and all(s.fingerprint != found.fingerprint for s in out):
                out.append(found)
        return out

    def get(self, fingerprint: str) -> TrustedSigner | None:
        return next((s for s in self.items() if s.fingerprint == fingerprint), None)

    def _save(self, items: list[TrustedSigner]) -> None:
        write_atomic(self.file, HEADER + "".join(s.line() + "\n" for s in items), 0o600)

    def add(self, name: str, kind: str, key: str) -> TrustedSigner:
        """Trust a key under `name`, dated now. Refused for a key trusted already."""
        with self._lock:
            items = self.items()
            its = fingerprint(f"{kind} {key}")
            same = next((s for s in items if s.fingerprint == its), None)
            if same is not None:
                raise InvalidSigner(
                    "JIG trusts that key already, as “{name}” ({fingerprint})",
                    name=same.name,
                    fingerprint=its,
                )
            now = datetime.now(UTC).isoformat(timespec="seconds")
            made = TrustedSigner(checked_name(name), kind, key, its, now)
            self._save([*items, made])
            return made

    def remove(self, fingerprint: str) -> TrustedSigner:
        """Stop trusting a key. LookupError when it isn't trusted."""
        with self._lock:
            items = self.items()
            gone = next((s for s in items if s.fingerprint == fingerprint), None)
            if gone is None:
                raise LookupError(fingerprint)
            self._save([s for s in items if s is not gone])
            return gone

    def reset(self) -> None:
        """None at all, as on a first start."""
        with self._lock:
            self.file.unlink(missing_ok=True)


OWN_HEADER = (
    "# The SSH keys the user has signed a package with in JIG, by id and fingerprint, kept by JIG "
    "(docs/library/sharing/signing.md#your-own-keys).\n"
)


class OwnSigners:
    """The keys the user signed a package with through the editor (`operations/signing.py`'s
    `export_signed` and `download_signed`, the user's alone): `own_signers` in the config folder,
    beside `trusted_signers`, mode 0600, a line each of a key's id and fingerprint. Only these of
    JIG's SSH keys are the user's own for a signature: one imported or made, by a node or anyone,
    isn't until the user signs with it. Recording is never an `Operations` method."""

    def __init__(self, file: Path):
        self.file = file
        self._lock = threading.RLock()

    def items(self) -> set[tuple[str, str]]:
        try:
            text = self.file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return set()
        out: set[tuple[str, str]] = set()
        for line in text.splitlines():
            parts = line.split()
            if len(parts) == 2 and not line.startswith("#"):
                out.add((parts[0], parts[1]))
        return out

    def has(self, id: str, fingerprint: str) -> bool:
        return (id, fingerprint) in self.items()

    def _save(self, items: set[tuple[str, str]]) -> None:
        write_atomic(self.file, OWN_HEADER + "".join(f"{i} {f}\n" for i, f in sorted(items)), 0o600)

    def add(self, id: str, fingerprint: str) -> None:
        with self._lock:
            items = self.items()
            if (id, fingerprint) not in items:
                self._save({*items, (id, fingerprint)})

    def forget(self, id: str) -> None:
        """A key deleted: its packages are from an unknown signer again."""
        with self._lock:
            items = self.items()
            kept = {(i, f) for i, f in items if i != id}
            if kept != items:
                self._save(kept)

    def reset(self) -> None:
        with self._lock:
            self.file.unlink(missing_ok=True)

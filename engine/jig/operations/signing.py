"""Signing packages (docs/library/sharing/signing.md#signing): a package signed on export with one
of JIG's SSH keys (Sign With), its signature checked and its signer named on inspecting, and the
Trusted Signers, listed and removed as Preferences and their nodes do.

Signing a package and trusting a signer are the user's alone
(docs/architecture/operations/how-it-works.md#the-exceptions): a signature lends the user's trust to
everyone who trusts their key, and trusting one is lasting trust in everything that key signs later,
which a workflow or an agent shouldn't grant. So `export_signed`, `download_signed` and
`trust_signer` are deliberately not methods of `Operations`, which nodes reach through
`ctx.ops`; only their endpoints call them, from the editor, signed in."""

from __future__ import annotations

import functools
from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from .. import sharing, ssh
from ..messages import said_of
from ..ssh.keys import fingerprint as key_fingerprint
from .base import Cause, Invalid, NotFound, OperationsBase

if TYPE_CHECKING:
    from pathlib import Path

    from . import Operations

# How many packages' signatures are remembered once checked (`_signed_by`): enough for asset
# libraries of many packages, each vetted whenever its library is read again.
CHECKED_KEPT = 512
LOCKED = (
    "The secrets are locked until someone signs in to JIG: a package can't be signed with an SSH "
    "key until then"
)


def _signer(s: sharing.TrustedSigner) -> dict[str, Any]:
    """As Preferences and List Trusted Signers show one: its name, type, fingerprint, public
    line and when it was added."""
    return {**asdict(s), "public_key": s.public}


class SigningOps(OperationsBase):
    @functools.cached_property
    def trusted_signers(self) -> sharing.TrustedSigners:
        """The keys in the config folder's `trusted_signers`."""
        return sharing.TrustedSigners(self.paths.trusted_signers)

    @functools.cached_property
    def _own_signers(self) -> sharing.OwnSigners:
        """The SSH keys the user has signed a package with, `own_signers` in the config folder:
        recorded only by `export_signed` and `download_signed`, the user's alone."""
        return sharing.OwnSigners(self.paths.own_signers)

    def list_trusted_signers(self) -> list[dict[str, Any]]:
        return [_signer(s) for s in self.trusted_signers.items()]

    def remove_trusted_signer(self, fingerprint: str, cause: Cause | None = None) -> dict[str, Any]:
        """Stop trusting a key: packages it signs are then from an unknown signer."""
        try:
            given = ssh.fingerprint_given(fingerprint)
        except ssh.InvalidHost as e:
            raise Invalid(str(e)) from e
        try:
            gone = self.trusted_signers.remove(given)
        except LookupError as e:
            raise NotFound("JIG doesn't trust the key {fingerprint}", fingerprint=given) from e
        self._done(f"Stopped trusting “{gone.name}” ({gone.fingerprint}) to sign packages", cause)
        self._changed("trusted_signers")
        return _signer(gone)

    @functools.cached_property
    def _signatures_checked(self) -> dict[str, Any]:
        """Who signed each package lately checked, by its file's fingerprint: the same bytes
        have the same signature, so Import after Inspect doesn't hash every entry again."""
        return {}

    def _signed_by(self, pkg: sharing.Package) -> sharing.Checked | None:
        """Who signed a package, everything in it checked against their list
        (`sharing.checked_zip`): None when it isn't signed, SignatureBroken (or PackageError)
        when it's broken. Remembered by its fingerprint, which is its bytes'; whether the key is
        trusted is asked each time."""
        if pkg.zip is None:
            return None
        known = self._signatures_checked
        got = known.get(pkg.fingerprint or "")
        if got is None:
            try:
                got = sharing.checked_zip(pkg.zip)
            except (sharing.SignatureBroken, sharing.PackageError) as e:
                got = e
            if pkg.fingerprint:
                known[pkg.fingerprint] = got
                while len(known) > CHECKED_KEPT:
                    known.pop(next(iter(known)))
        if isinstance(got, BaseException):
            raise got
        return got

    def _package_signature(self, pkg: sharing.Package) -> dict[str, Any]:
        """A package's signature, as Inspect gives it: `state` is `trusted` (its key a trusted
        signer's, named in `signer`), `unknown` (it holds, but the key isn't trusted),
        `unsigned`, or `broken`, with `why`: changed since it was signed, or not a signature
        that holds."""
        try:
            who = self._signed_by(pkg)
        except (sharing.SignatureBroken, sharing.PackageError) as e:
            return {"state": "broken", "signer": None, "why": str(e), "why_said": said_of(e)}
        if who is None:
            return {"state": "unsigned", "signer": None, "why": "", "why_said": None}
        trusted = self.trusted_signers.get(who.fingerprint)
        signer = {"name": trusted.name if trusted else "", **asdict(who)}
        if trusted:
            signer["added"] = trusted.added
        elif own := self._own_key(who.fingerprint):
            # Signed with an SSH key the user has signed with here: theirs, so trusted without
            # being added (docs/library/sharing/signing.md#your-own-keys).
            signer.update(name=own.name, own=True)
            trusted = True
        state = "trusted" if trusted else "unknown"
        return {"state": state, "signer": signer, "why": "", "why_said": None}

    def _own_key(self, fingerprint: str) -> ssh.SshKey | None:
        """This install's SSH key with that fingerprint, if it keeps one and the user has signed
        a package with it (`_own_signers`). A key imported or made, by a node or an agent too,
        isn't the user's own until then, or importing one would trust whatever it signed."""
        own = self._own_signers.items()
        keys = (k for k in self.ssh_keys.items() if k.fingerprint == fingerprint)
        return next((k for k in keys if (k.id, fingerprint) in own), None)

    def _signature_allowed(self, pkg: sharing.Package, allow_untrusted: bool) -> dict[str, Any]:
        """A package's signature (`_package_signature`) if it may be imported
        (docs/library/sharing/signing.md#checked-at-import): a broken one never is; one unsigned or
        signed by a key JIG doesn't trust only with `allow_untrusted`, which File › Import
        gives once the user has looked at it and the Import File node never does."""
        try:
            self._signed_by(pkg)
        except (sharing.SignatureBroken, sharing.PackageError) as e:
            raise Invalid("Its signature is broken, so it isn't imported: {why}", why=e) from e
        sig = self._package_signature(pkg)
        if sig["state"] == "trusted" or allow_untrusted:
            return sig
        if sig["state"] == "unknown":
            raise Invalid(
                "It's signed by a key JIG doesn't trust ({fingerprint}), so it isn't imported "
                "unasked: import it from File › Import, which shows what's in it first and can "
                "trust its signer. The Import File node imports only what a trusted signer "
                "signed",
                fingerprint=sig["signer"]["fingerprint"],
            )
        raise Invalid(
            "It isn't signed, so nothing says who made it, and it isn't imported unasked: import "
            "it from File › Import, which shows what's in it first. The Import File node imports "
            "only what a trusted signer signed"
        )


# ── The user's alone (docs/architecture/operations/how-it-works.md#the-exceptions) ─────────


def trust_signer(ops: Operations, public_key: str, fingerprint: str, name: str = "") -> dict:
    """Trust a key to sign packages: its public line, and the fingerprint the user confirmed
    with its owner, which must be its own. Deliberately not a method of `Operations`: only the
    editor's Trusted Signers calls this, through its endpoint, so a workflow or an agent can
    never trust a key for the user. An empty name is the key's comment."""
    try:
        kind, key, comment = sharing.public_key(public_key)
        name = sharing.checked_name(name or comment)
    except sharing.InvalidSigner as e:
        raise Invalid(str(e)) from e
    try:
        given = ssh.fingerprint_given(fingerprint)
    except ssh.InvalidHost as e:
        raise Invalid(str(e)) from e
    its = key_fingerprint(f"{kind} {key}")
    if given != its:
        raise Invalid(
            "That key's fingerprint is {fingerprint}, not the {given} you confirmed: nothing was "
            "trusted",
            fingerprint=its,
            given=given,
        )
    try:
        made = ops.trusted_signers.add(name, kind, key)
    except sharing.InvalidSigner as e:
        raise Invalid(str(e)) from e
    said = f"Trusted “{made.name}” ({made.fingerprint}) to sign packages"
    # The operation's record, as every change to the user's data has, and the security log's.
    ops._done(said, None)
    ops.security.note("signer_trusted", said)
    ops._changed("trusted_signers")
    return _signer(made)


def _signing_key(ops: Operations, sign_package_with: str) -> ssh.SshKey:
    """One of JIG's SSH keys by its id, or else by its name (one key's alone)."""
    wanted = sign_package_with.strip()
    items = ops.ssh_keys.items()
    found = [k for k in items if k.id == wanted] or [k for k in items if k.name == wanted]
    if not found:
        raise NotFound("There's no SSH key {id}", id=wanted)
    if len(found) > 1:
        raise Invalid("Several SSH keys are named “{name}”: give its id", name=wanted)
    return found[0]


def _package_signer(ops: Operations, sign_package_with: str) -> tuple[sharing.Signer, ssh.SshKey]:
    """What signs a package with Sign With, one of JIG's SSH keys, its private half opened in
    memory only for this export. Refused while the secrets are locked."""
    key = _signing_key(ops, sign_package_with)
    if ops.ssh_keys.locked(key.id):
        raise Invalid(LOCKED)
    private = ops.ssh_keys.private.opened().get(key.id)
    if private is None:
        raise Invalid("The SSH key “{name}” has no private half to sign with", name=key.name)
    try:
        return sharing.Signer(private), key
    except sharing.CantSign as e:
        raise Invalid(str(e)) from e


def _signed_with(ops: Operations, key: ssh.SshKey) -> None:
    """The user signed a package with `key`: it's their own from now on, so what it signs is
    trusted here (docs/library/sharing/signing.md#your-own-keys)."""
    ops._own_signers.add(key.id, key.fingerprint)


def export_signed(
    ops: Operations, path: Any, data: sharing.Package, sign_package_with: str
) -> dict[str, str]:
    """`export_file`, the package signed with one of JIG's SSH keys, by id or name. Deliberately
    not a method of `Operations`: only the export endpoints call this, for the editor signed in,
    so a workflow or an agent can never sign a package with the user's key."""
    signer, key = _package_signer(ops, sign_package_with)
    done = ops._export_file(path, data, None, (signer, key))
    _signed_with(ops, key)
    return done


def download_signed(
    ops: Operations, data: sharing.Package, sign_package_with: str
) -> tuple[Path, str]:
    """`export_download`, signed as `export_signed` signs one, and as deliberately apart."""
    signer, key = _package_signer(ops, sign_package_with)
    done = ops._export_download(data, (signer, key))
    _signed_with(ops, key)
    return done

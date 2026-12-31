"""Operations' errors (docs/architecture/operations/README.md), each raised with a message id and
its values (`messages.py`), which the editor translates: `Invalid("No workflow {name}", name=key)`.
The API answers each with its status (`api/common.py`)."""

from __future__ import annotations

from pathlib import Path

from ..messages import Said, msg


class NotFound(Said, LookupError):
    pass


class Invalid(Said, ValueError):
    pass


class Taken(Invalid):
    """Something is already at `path` and Overwrite is off: the editor asks to replace it."""

    def __init__(self, text: str, path: Path, /, **values: object):
        super().__init__(text, **values)
        self.path = path


class Changed(Invalid):
    """A file isn't what the caller last saw (Expect's hash): an undo that would write over a
    change made since is refused (docs/editors/sequencer.md#editing)."""

    def __init__(self, text: str, path: Path, /, **values: object):
        super().__init__(text, **values)
        self.path = path


class ForGood(Invalid):
    """Refused for good, as nothing done later lets it go: the id an undo would bring back is
    taken, or the copy it would bring back from is gone. The editor drops such an undo step
    (docs/editors/window/saving-and-undo.md#how-it-works)."""


# ForGood's messages for a calendar and an address book, each said by its name.
CALENDAR_TAKEN = msg("“{name}” can't be brought back: another calendar has its id")
CALENDAR_GONE = msg("“{name}” couldn't be brought back: the copy kept of its events is gone")
BOOK_TAKEN = msg("“{name}” can't be brought back: another address book has its id")
BOOK_GONE = msg("“{name}” couldn't be brought back: the copy kept of its contacts is gone")

# Unsent's message.
UNSENT = msg("“{name}” has changes its server hasn't taken, which would be lost: {error}")


class Unsent(Invalid):
    """An account's calendar or address book has changes its server hasn't taken, and deleting
    it would lose them: refused unless `discard`, so the editor asks (`count` of them)."""

    def __init__(self, text: str, count: int, /, **values: object):
        super().__init__(text, **values)
        self.count = count


class Unconfirmed(Invalid):
    """What can't be undone, asked without saying it's meant (removing a container's volumes,
    pruning): refused unless `confirm`, so the editor asks first
    (docs/editors/containers/managing.md#asked-first)."""


class WrongPassphrase(Invalid):
    pass


class HostKeyChanged(Invalid):
    """An SSH host offers a different key of a type JIG trusts for it: the host was set up
    again, or someone is in the way. Preferences warns rather than shows an error
    (docs/architecture/ssh-keys/hosts.md#known-hosts)."""


class SignerChanged(Invalid):
    """An update of a package signed by another key than the version imported, or unsigned
    when that was signed: its author changed keys, or someone is passing off a package of their
    own. Refused as a changed host key is, until the earlier import is forgotten
    (docs/library/sharing/versions.md#updating)."""


class UntrustedLibrary(Invalid):
    """An asset library's packages (`.jig`) not all signed by a trusted signer: unsigned, or by
    a key JIG doesn't trust. Added only when the user says so, as File › Import asks; a node
    never does (docs/library/assets.md#asset-libraries). `packages`: each one's file name and
    signature, as Inspect gives it."""

    def __init__(self, text: str, packages: list[dict], /, **values: object):
        super().__init__(text, **values)
        self.packages = packages


class Locked(Invalid):
    """The workflow is locked (docs/graph/model.md#locked-workflows)."""


class WrongType(Invalid, TypeError):
    """A value isn't of the type asked for: a list given text, say."""


class Failed(Said, RuntimeError):
    """What the operation started didn't finish: a run, a model's answer."""


class Unavailable(Said, Exception):
    """Something the operation needs can't be reached: the database is busy or failing."""

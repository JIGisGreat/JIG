"""Mail (docs/communication/mail/README.md): each account's folders and their sync state
(`folders.py`), messages indexed as records (`messages.py`, `store.py`), their bodies kept in the
cache (`bodies.py`), and IMAP's responses read (`imap.py`, `utf7.py`). Syncing is
`operations/mail_sync.py`'s, the operations `operations/mail.py`'s."""

from .bodies import Bodies
from .folders import Folder, MailState, MailStates, Pending
from .messages import message_json
from .store import MailStore

__all__ = [
    "Bodies",
    "Folder",
    "MailState",
    "MailStates",
    "MailStore",
    "Pending",
    "message_json",
]

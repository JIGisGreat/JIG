"""`mail_server.py`'s IMAP server on its own, for the browser suite and for trying the Mail editor
by hand against a scratch engine: an Inbox of `count` messages (one in HTML with its own picture
and one from the web, the rest plain, some read, flagged or with an attachment, two in a thread),
Drafts, Sent, a Trash and an Archive, and `smtp_server.py`'s SMTP server beside it for sending.
With `--ana-once`, Ana sends only the first, the oldest, and Bo the rest. It prints their
addresses as a line of JSON and serves until its input closes.

    uv run --project engine python engine/tests/serve_mail.py 2000
"""

from __future__ import annotations

import json
import sys
import time
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import formatdate
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from mail_server import ACCOUNT, ImapServer, message  # noqa: E402
from smtp_server import SmtpServer  # noqa: E402

PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
    b"\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99"
    b"=\x1d\x00\x00\x00\x00IEND\xaeB`\x82"
)
SENDERS = ["Ana Lima <ana@example.com>", "Bo Chen <bo@example.org>", "Shop <news@shop.example>"]


def newsletter() -> bytes:
    """The newest message, dated now: the tests look for it at the top of the Inbox."""
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = SENDERS[2], ACCOUNT["email"], "This week's sale"
    m["Date"], m["Message-ID"] = formatdate(), "<sale@shop.example>"
    m.set_content("Everything is half off.")
    m.add_alternative(
        '<html><body><h1>Half off</h1><img src="cid:logo" alt="Logo">'
        '<img src="https://pictures.shop.example/pixel.gif" alt="Tracker">'
        '<p><a href="https://shop.example/">Shop now</a></p></body></html>',
        subtype="html",
    )
    rich = m.get_body(preferencelist=("html",))
    assert isinstance(rich, EmailMessage)
    rich.add_related(PNG, "image", "png", cid="<logo>")
    return m.as_bytes(policy=SMTP)


def fill(s: ImapServer, count: int, ana_once: bool = False) -> None:
    s.make("Trash", "\\Trash")
    s.make("Archive", "\\Archive")
    start = time.time() - count * 600
    for n in range(count - 1):
        day = time.gmtime(start + n * 600)
        raw = message(
            f"Message {n + 1}" if n else "Plans for Friday",
            sender=SENDERS[1 if ana_once and n else n % 2],
            text=f"Message number {n + 1}.\nSee https://example.com/{n + 1}",
            date=time.strftime("%a, %d %b %Y %H:%M:%S +0000", day),
            message_id="<plans@example.com>" if n == 0 else f"<m{n}@example.com>",
            reply_to="<plans@example.com>" if n == count - 2 else "",
            attachment=("notes.pdf", b"%PDF-1.4 notes") if n % 50 == 7 else None,
        )
        flags = ("\\Seen",) if n < count - 10 else ()
        s.add("INBOX", raw, flags + (("\\Flagged",) if n % 97 == 3 else ()))
    s.add("INBOX", newsletter())


if __name__ == "__main__":
    server, outgoing = ImapServer(), SmtpServer()
    fill(server, max(2, int(sys.argv[1]) if len(sys.argv) > 1 else 50), "--ana-once" in sys.argv)
    print(json.dumps({"url": server.url, "smtp": outgoing.url, **ACCOUNT}), flush=True)
    sys.stdin.read()
    server.stop()
    outgoing.stop()

"""A message's HTML as a page of its own (docs/communication/mail/servers-and-syncing.md#messages),
shown in the Mail editor's frame: nothing in it can run, its links open in a new tab without saying
where they came from, its `cid:` pictures are put in it, and pictures from the web load only when
they're asked for, as a picture's address tells its sender the mail was read."""

from __future__ import annotations

import base64
import re
from email import message_from_bytes, policy
from email.message import EmailMessage

# Pictures put in the page: none that can hold a script (SVG), as `api/files.py` has it.
SHOWN = frozenset({"image/png", "image/jpeg", "image/gif", "image/webp", "image/avif", "image/bmp"})
# Where a picture, a background or a style's url() comes from the web.
WEB = re.compile(
    r"""(?:\b(?:src|srcset|background|poster)\s*=\s*["']?\s*|url\(\s*["']?\s*)(?:https?:)?//""",
    re.IGNORECASE,
)
CID = re.compile(r"""cid:([^"'\s)>]+)""", re.IGNORECASE)
# A leading doctype, which stays first or the page falls into quirks mode.
DOCTYPE = re.compile(r"\s*<!doctype[^>]*>", re.IGNORECASE)
# What could fetch or go somewhere by itself, which the policy can't all stop: links, which
# prefetch, and every `http-equiv`, a refresh among them, which moves the frame (its value may
# be written in character references, so none is kept). A tag's quoted values may hold `>`.
TAG = r"""(?:[^>"']|"[^"]*"|'[^']*')*>"""
GONE = re.compile(rf"<(?:link|meta)\b{TAG}", re.IGNORECASE)


def _gone(tag: re.Match[str]) -> str:
    t = tag.group(0).lower()
    return "" if t.startswith("<link") or "http-equiv" in t else tag.group(0)


# Before the message's own, so its styles win: mail is written for a white page. Links' names
# aren't looked up before they're opened, which would say the mail was read.
START = (
    '<meta name="referrer" content="no-referrer">'
    '<meta http-equiv="x-dns-prefetch-control" content="off"><base target="_blank">'
    "<style>html{background:#fff}body{margin:0.75rem;font-family:sans-serif;"
    "overflow-wrap:anywhere}img{max-width:100%;height:auto}</style>"
)


def _first(markup: str, start: str) -> str:
    """`start` at the very start of the document, before any of the message's markup, so it's the
    first thing parsed: after a tag, or a match inside a comment, the sender's own markup (a
    picture) would be parsed before it. Only a doctype may come before."""
    doctype = DOCTYPE.match(markup)
    at = doctype.end() if doctype else 0
    return markup[:at] + start + markup[at:]


def web_pictures(markup: str) -> bool:
    """Whether HTML has pictures from the web."""
    return bool(WEB.search(markup))


def policy_of(pictures: bool) -> str:
    """The page's Content-Security-Policy: a sandbox in which nothing runs and forms aren't sent,
    whose links open outside it; nothing loaded but its own pictures and styles, and pictures
    from the web when `pictures`."""
    img = "data: https: http:" if pictures else "data:"
    return (
        "sandbox allow-popups allow-popups-to-escape-sandbox; default-src 'none'; "
        f"img-src {img}; style-src 'unsafe-inline'; font-src data:"
    )


def served(markup: str, pictures: bool) -> str:
    """A page as the editor's frame shows it, from its `srcdoc` (fetched with the session's key,
    which a frame's address can't send): the policy in it too, as a frame given its page that
    way has none of the response's. Its sandbox is the frame's own `sandbox`."""
    policy = policy_of(pictures).split("; ", 1)[1]
    meta = f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
    return _first(markup, meta)


def page_headers(pictures: bool) -> dict[str, str]:
    """The headers a page for a frame is sent with: never kept, never sniffed as something else,
    no referrer, no names looked up ahead, and the policy."""
    return {
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
        "referrer-policy": "no-referrer",
        "x-dns-prefetch-control": "off",
        "content-security-policy": policy_of(pictures),
    }


def _inline(m: EmailMessage) -> dict[str, str]:
    """The message's pictures by content id, as `data:` addresses."""
    out = {}
    for part in m.walk():
        cid = str(part.get("Content-ID", "") or "").strip().strip("<>").strip()
        kind = part.get_content_type()
        if not cid or kind not in SHOWN:
            continue
        payload = part.get_payload(decode=True)
        if isinstance(payload, bytes):
            out[cid.lower()] = f"data:{kind};base64,{base64.b64encode(payload).decode()}"
    return out


def page(raw: bytes) -> str:
    """A message's HTML as a page, with its pictures in it; empty when it has no HTML."""
    m = message_from_bytes(raw, policy=policy.default)
    assert isinstance(m, EmailMessage)
    rich = m.get_body(preferencelist=("html",))
    if not isinstance(rich, EmailMessage):
        return ""
    try:
        markup = rich.get_content()
    except (LookupError, ValueError, AssertionError):
        payload = rich.get_payload(decode=True)
        markup = payload.decode("utf-8", "replace") if isinstance(payload, bytes) else ""
    if not isinstance(markup, str) or not markup.strip():
        return ""
    found = _inline(m)
    return framed(CID.sub(lambda x: found.get(x.group(1).lower(), "data:,"), markup))


def framed(markup: str) -> str:
    """HTML made a page for a frame: what could fetch or move it by itself taken out, and the
    page's own start before it (a message's, and an event's description)."""
    markup = GONE.sub(_gone, markup)
    return _first(markup, START)

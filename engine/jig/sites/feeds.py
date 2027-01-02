"""A site's feeds (docs/library/sites/posts.md#the-feed-and-the-search-index): Atom, of a post
type's latest posts, each language's its own
(docs/library/sites/languages.md#published-in-each-language)."""

from __future__ import annotations

from datetime import UTC, datetime
from xml.sax.saxutils import escape, quoteattr

from .posts import when
from .spans import FEED, FEED_FILE, Entry


def _stamp(text: str) -> str:
    got = when(text)
    return (got or datetime.now(UTC)).isoformat().replace("+00:00", "Z")


def feed(
    name: str,
    base: str,
    es: list[Entry],
    file: str = FEED_FILE,
    home: str = "/",
    lang: str = "",
) -> str:
    """An Atom feed of a post type's latest posts, `base` the site's address, whole as a feed
    needs: Posts' at `feed.xml`, another's at its `file`, its `home` its index page; in `lang`,
    the site's Language, when it has one."""
    top = base.rstrip("/")
    shown = es[:FEED]
    said = f" xml:lang={quoteattr(lang)}" if lang else ""
    updated = max((_stamp(e.published) for e in shown), default=_stamp(""))
    out = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<feed xmlns="http://www.w3.org/2005/Atom"{said}>',
        f"<title>{escape(name)}</title>",
        f"<id>{escape(top + home)}</id>",
        f'<link rel="alternate" href={quoteattr(top + home)}/>',
        f'<link rel="self" href={quoteattr(f"{top}/{file}")}/>',
        f"<updated>{updated}</updated>",
        f"<author><name>{escape(name)}</name></author>",
        "<generator>JIG</generator>",
    ]
    for e in shown:
        url = top + e.address
        out += [
            "<entry>",
            f"<title>{escape(e.title)}</title>",
            f"<id>{escape(url)}</id>",
            f'<link rel="alternate" href={quoteattr(url)}/>',
            f"<published>{_stamp(e.date.isoformat() if e.date else e.published)}</published>",
            f"<updated>{_stamp(e.published)}</updated>",
        ]
        if e.summary:
            out.append(f"<summary>{escape(e.summary)}</summary>")
        out += [f"<category term={quoteattr(t)}/>" for t in e.tags]
        out.append("</entry>")
    out.append("</feed>")
    return "\n".join(out) + "\n"

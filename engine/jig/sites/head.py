"""What a published page's head says
(docs/library/sites/publishing-basics.md#what-a-pages-head-says): its title with the site's, its
description, the site's icon, its whole address, and what a link to it shows where it's shared (Open
Graph, and a card's size). Written as a page is, and again in place when what it says of the site
changes (`set_head`), without drawing the page again. Its foot, kept the same way, is the site's
Source Code Link when it's on (`foot`).

Also the site's icon and share picture made into files a browser and a link preview read."""

from __future__ import annotations

import html
import io
import re
from pathlib import Path

from PIL import Image

from .. import files
from ..version import SOURCE
from .language_links import folder_of
from .post_types import POSTS, all_feed_file, feed_file
from .store import ASSETS, Published, Site
from .translations import is_home, language_at, type_name

# Between a page's title and the site's name.
SEPARATOR = " · "
# What `write_page` writes after the head, which ends it.
GENERATOR = '<meta name="generator" content="JIG">'
# The head, from its title to the generator line, and the lines a page published before E127
# had after the generator, which its head now says.
HEAD = re.compile(r"<title>.*?(?=" + re.escape(GENERATOR) + ")", re.S)
OLD_LINKS = re.compile(
    r'<link rel="(?:canonical|alternate)" (?:type="application/atom\+xml" )?href="[^"]*">\n'
)
# A page's `<html lang>`, said again when the site's Language changes.
LANG = re.compile(r'<html lang="[^"]*"')
# The site's Source Code Link, the last thing in a page's body when it's on
# (docs/library/sites/publishing-basics.md#source-code-link), found by its mark to be said again or
# taken out.
FOOT = re.compile(r"<div data-jig-source[^>]*>.*?</div>\n", re.S)
ALIGN = "center"  # CSS's keyword
FOOT_STYLE = f"margin:0;padding:0.75rem 1rem;text-align:{ALIGN};font-size:0.75rem;opacity:0.7"
# The largest an icon and a share picture are kept: an icon's side, a picture's width.
ICON_SIDE = 256
SHARE_WIDTH = 1200


def page_title(title: str, site: str, address: str) -> str:
    """A page's `<title>`: its own and the site's, `About · Blog`; the home page's, or one named
    as the site is, the site's alone."""
    own = title.strip()
    if address == "/" or not own or own.casefold() == site.strip().casefold():
        return site.strip() or own
    return f"{own}{SEPARATOR}{site.strip()}"


def _meta(kind: str, name: str, value: str) -> str:
    return f'<meta {kind}="{name}" content="{html.escape(value)}">\n'


def head(
    s: Site,
    p: Published,
    way: str,
    missing: bool = False,
    alternates: dict[str, str] | None = None,
) -> str:
    """What a page's head says, from its title to before the generator line: `way` the path to
    the site's top from it (`../`), `missing` for the site's missing page, which has no address
    of its own and isn't shared, `alternates` its versions in the site's languages by `hreflang`
    (`language_links.Versions.alternates`). A whole address needs the site's (its canonical link,
    its versions, the feed, og:url and og:image), so without one they're left out. A page's feeds
    are its language's (`/fr/feed.xml`)."""
    top = s.address.rstrip("/")
    title = page_title(p.title, s.name, "/" if is_home(s, p.address) else p.address)
    description = (p.description or s.description).strip()
    out = f"<title>{html.escape(title)}</title>\n"
    if description and not missing:
        out += _meta("name", "description", description)
    if icon := s.kept.get("icon"):
        kind = "image/svg+xml" if icon.endswith(".svg") else "image/png"
        out += f'<link rel="icon" type="{kind}" href="{way}{ASSETS}/{icon}">\n'
    if missing:
        return out
    if top:
        out += f'<link rel="canonical" href="{html.escape(top + p.address)}">\n'
        for tag, at in (alternates or {}).items():
            href = html.escape(top + at)
            out += f'<link rel="alternate" hreflang="{html.escape(tag)}" href="{href}">\n'
        language = language_at(s, p.address)
        mine = folder_of(language) if s.languages else ""
        # A post's or an index page's own post type's feed; any other page's, Posts'.
        # A site with more than one post type adds the feed of all their posts, each titled.
        own = p.index or p.post_type or POSTS
        feed = html.escape(f"{top}/{mine}{feed_file(own)}")
        link = '<link rel="alternate" type="application/atom+xml"'
        types = s.types()
        if len(types) > 1:
            kind = next((t for t in types if t.id == own), None)
            mine_called = type_name(s, kind, language) if kind and own != POSTS else ""
            name = html.escape(f"{mine_called} · {s.name}" if mine_called else s.name)
            out += f'{link} title="{name}" href="{feed}">\n'
            every = html.escape(f"{top}/{mine}{all_feed_file()}")
            title = html.escape(f"{s.name} · Everything")
            out += f'{link} title="{title}" href="{every}">\n'
        else:
            out += f'{link} href="{feed}">\n'
    out += _meta("property", "og:site_name", s.name)
    out += _meta("property", "og:title", p.title.strip() or s.name)
    out += _meta("property", "og:type", "article" if p.post else "website")
    if description:
        out += _meta("property", "og:description", description)
    if top:
        out += _meta("property", "og:url", top + p.address)
    picture = share_picture(s, p)
    if picture:
        out += _meta("property", "og:image", picture)
    out += _meta("name", "twitter:card", "summary_large_image" if picture else "summary")
    return out


def foot(s: Site) -> str:
    """A page's foot: the site's Source Code Link, where JIG's source is (`version.SOURCE`),
    when it's on and JIG names one; else nothing."""
    if not (s.source_link and SOURCE):
        return ""
    link = f'<a href="{html.escape(SOURCE)}" rel="noopener">Source code</a>'
    return f'<div data-jig-source style="{FOOT_STYLE}">{link}</div>\n'


def with_foot(body: str, text: str) -> str:
    """A page from its `</head>` on with its foot made `text`: one there taken out, and `text`
    put before its `</body>`."""
    body = FOOT.sub("", body)
    if not text:
        return body
    at = body.rfind("</body>")
    return body if at < 0 else body[:at] + text + body[at:]


def share_picture(s: Site, p: Published) -> str:
    """A page's share picture, whole: a post's own, or the site's; a web address as it is, and
    a file of the site's only with the site's address."""
    own = p.image or ""
    if own.startswith(("https://", "http://")):
        return own
    name = own or s.kept.get("image", "")
    top = s.address.rstrip("/")
    return f"{top}/{ASSETS}/{name}" if name and top else ""


def set_head(target: Path, text: str, end: str = "", lang: str = "") -> bool:
    """A page's head said again in place, its foot made `end`, and its `<html lang>` made `lang`
    when one's given (the site's Language), the rest as it was; whether it changed."""
    old = target.read_text(encoding="utf-8")
    top, sep, rest = old.partition("</head>")
    if not sep or not HEAD.search(top):
        return False
    top = HEAD.sub(lambda _: text, OLD_LINKS.sub("", top), count=1)
    if lang:
        top = LANG.sub(lambda _: f'<html lang="{html.escape(lang)}"', top, count=1)
    new = top + sep + with_foot(rest, end)
    if new == old:
        return False
    files.write_bytes(target, new.encode(), True)
    return True


# ── Pictures ─────────────────────────────────────────────────────────────────


def icon_file(data: bytes, svg: bool = False) -> tuple[str, bytes]:
    """An icon as a browser shows it: a PNG no larger than `ICON_SIDE` a side; its type and
    bytes. A ValueError for what isn't a picture, an SVG too: it can hold scripts, and nothing
    here draws one."""
    if svg:
        raise ValueError("an SVG can't be an icon: use a PNG, JPEG or WebP picture")
    picture = _opened(data)
    picture.thumbnail((ICON_SIDE, ICON_SIDE))
    out = io.BytesIO()
    picture.convert("RGBA").save(out, "PNG", optimize=True)
    return "image/png", out.getvalue()


def share_file(data: bytes) -> tuple[str, bytes]:
    """A share picture as link previews read it: no wider than `SHARE_WIDTH`, a PNG if it's
    see-through, else a JPEG; its type and bytes."""
    picture = _opened(data)
    picture.thumbnail((SHARE_WIDTH, SHARE_WIDTH * 4))
    out = io.BytesIO()
    if picture.mode in ("RGBA", "LA", "P") and _see_through(picture):
        picture.convert("RGBA").save(out, "PNG", optimize=True)
        return "image/png", out.getvalue()
    picture.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
    return "image/jpeg", out.getvalue()


def _see_through(picture: Image.Image) -> bool:
    """Whether any of a picture is see-through."""
    low = picture.convert("RGBA").getchannel("A").getextrema()[0]
    return isinstance(low, (int, float)) and low < 255


def _opened(data: bytes) -> Image.Image:
    try:
        picture = Image.open(io.BytesIO(data))
        picture.load()
    except Exception as e:
        raise ValueError("it isn't a picture JIG reads") from e
    return picture

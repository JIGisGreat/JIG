"""What a site publishes, in its folder (docs/library/sites/publishing.md#publishing-a-page): a page
as the publish page drew it, an `index.html` at its address, with its stylesheet and files in
`assets/` named by their contents; a redirect at an address a page moved from; and `assets/` kept to
what the pages use. Every address links to `assets/` relatively, so a site works wherever it's
served."""

from __future__ import annotations

import base64
import binascii
import hashlib
import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .. import files
from .forms import Form
from .store import ASSETS, MISSING

PAGE = "index.html"
# What on a page, as the publish page draws it, has a script of the site's make it work: a Search
# (docs/library/sites/posts.md#search), a Form (#forms), Tabs, Accordions and Carousels
# (#what-a-visitor-can-use), a background effect drawn on a canvas (#background-effects), and a
# Theme Switch (docs/library/sites/publishing-basics.md#light-and-dark), whose script runs as the
# head is read, so the side the reader chose is set before the page is drawn (`AT_ONCE`).
SIDES = "data-jig-sides"
SCRIPTS = {
    "data-jig-search": Path(__file__).with_name("search.js"),
    "data-jig-form": Path(__file__).with_name("forms.js"),
    "data-jig-moves": Path(__file__).with_name("moves.js"),
    "data-jig-effect": Path(__file__).with_name("effects.js"),
    SIDES: Path(__file__).with_name("sides.js"),
}
AT_ONCE = frozenset({SIDES})
# What the publish page puts where a file it hands over goes, numbered in its list.
HOLE = re.compile(r"__jig_asset_(\d+)__")
# Every page's generator line, and after it, on an unlisted page, the ask not to be indexed
# (docs/library/sites/publishing.md#visibility), switched in place by `set_unlisted`.
GENERATOR = '<meta name="generator" content="JIG">\n'
NOINDEX = '<meta name="robots" content="noindex">\n'
# A file in `assets/` as a page names it, with the `../` that reach the site's top.
NAMED = re.compile(r"((?:\.\./)*)" + ASSETS + r"/([0-9a-f]{16}\.[a-z0-9]+)")
EXTENSIONS = {
    "text/css": ".css",
    "text/javascript": ".js",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/avif": ".avif",
    "image/svg+xml": ".svg",
    "image/x-icon": ".ico",
    "image/vnd.microsoft.icon": ".ico",
    "font/woff2": ".woff2",
    "font/woff": ".woff",
    "font/ttf": ".ttf",
    "font/otf": ".otf",
    "application/font-woff": ".woff",
    "application/font-woff2": ".woff2",
    "application/x-font-ttf": ".ttf",
    "application/x-font-otf": ".otf",
}


@dataclass
class Snapshot:
    """What the publish page drew: the page's HTML and the CSS it uses, each with a hole for
    every file it names (`__jig_asset_<n>__`), the files themselves, and the components a
    reader can't use yet."""

    html: str
    css: str
    assets: list[tuple[str, bytes]] = field(default_factory=list)
    still: list[str] = field(default_factory=list)
    lang: str = "en"
    # Its theme's rules, a stylesheet apart, which the pages drawn in one theme share.
    theme: str = ""
    # Its Forms, what each takes.
    forms: list[Form] = field(default_factory=list)
    # The site's pages it links to, by target (`page:<key>`, `links.py`).
    links: list[str] = field(default_factory=list)
    # The missing page's title, in the language it's drawn in (`head.py`).
    title: str = ""

    @classmethod
    def read(cls, got: Any) -> Snapshot:
        """From what the page left in `window.jigPublished`; a ValueError for what isn't one."""
        if not isinstance(got, dict) or not isinstance(got.get("html"), str):
            raise ValueError("the publish page gave no page")
        assets: list[tuple[str, bytes]] = []
        for a in got.get("assets") or []:
            try:
                data = base64.b64decode(str(a.get("data") or ""), validate=True)
            except (binascii.Error, AttributeError) as e:
                raise ValueError("the publish page gave a file that can't be read") from e
            assets.append((str(a.get("type") or ""), data))
        lang = str(got.get("lang") or "en")
        try:
            forms = [Form.model_validate(f) for f in got.get("forms") or []]
        except ValidationError as e:
            raise ValueError(f"a form that can't be: {e.errors()[0].get('msg')}") from e
        return cls(
            got["html"],
            str(got.get("css") or ""),
            assets,
            [str(s) for s in got.get("still") or []],
            lang if re.fullmatch(r"[A-Za-z0-9-]{1,35}", lang) else "en",
            str(got.get("theme") or ""),
            forms,
            [str(t) for t in got.get("links") or [] if isinstance(t, str)],
            str(got.get("title") or "")[:200],
        )


def named(kind: str, data: bytes) -> str:
    """A file's name in `assets/`: its contents' hash and its type's extension."""
    ext = EXTENSIONS.get(kind.split(";")[0].strip().lower(), ".bin")
    return hashlib.sha256(data).hexdigest()[:16] + ext


def up(address: str) -> str:
    """The way from a page at `address` to the site's top: `../` for each of its parts."""
    return "../" * address.strip("/").count("/") + ("../" if address.strip("/") else "")


def page_file(folder: Path, address: str) -> Path:
    parts = address.strip("/")
    return folder.joinpath(*parts.split("/")) / PAGE if parts else folder / PAGE


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    files.write_bytes(path, data, True)


def _laid(folder: Path, shot: Snapshot) -> tuple[list[str], list[str], Any]:
    """What was drawn's files and stylesheets written into `assets/`: its stylesheets' names (its
    own, then its theme's), every name it uses, and what fills its holes given the way to
    `assets/`."""
    names = [write_asset(folder, kind, data) for kind, data in shot.assets]

    def filled(text: str, way: str) -> str:
        def one(m: re.Match[str]) -> str:
            n = int(m.group(1))
            return f"{way}{names[n]}" if n < len(names) else ""

        return HOLE.sub(one, text)

    # The stylesheet's files are beside it in `assets/`.
    sheets = [kept(folder, filled(shot.css, ""))]
    if shot.theme.strip():
        sheets.append(kept(folder, shot.theme))
    return sheets, list(dict.fromkeys([*sheets, *names])), filled


def write_asset(folder: Path, kind: str, data: bytes) -> str:
    """A file written into `assets/`, named by its contents, unless it's there; its name."""
    name = named(kind, data)
    if not (folder / ASSETS / name).is_file():
        _write(folder / ASSETS / name, data)
    return name


def kept(folder: Path, text: str, kind: str = "text/css") -> str:
    """A text written into `assets/`, named by its contents; its name."""
    return write_asset(folder, kind, text.encode())


def opening(lang: str, side: str) -> str:
    """A page's `<html>` and the start of its head: its `data-theme` and the browser's
    `color-scheme` (its form fields, scrollbars) those of the site's side, `light` or `dark`. A
    site on `both` starts light but for what the browser's told it prefers, and `sides.js`, in
    every page of one, sets both for the side shown, as the reader's system or switch has it."""
    theme = side if side in ("light", "dark") else "light"
    scheme = theme if side != "both" else "light dark"
    return (
        f'<html lang="{lang}" data-theme="{theme}">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="color-scheme" content="{scheme}">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    )


def write_page(
    folder: Path,
    address: str,
    shot: Snapshot,
    head: str,
    unlisted: bool = False,
    own: list[str] | None = None,
    foot: str = "",
    side: str = "light",
) -> tuple[Path, list[str]]:
    """The page written at `address`, its files and stylesheet into `assets/`, and with a Search
    or a Form, the script that makes it work; its file, and the names in `assets/` it uses, with
    `own`, those its head names. `head` is what its head says of it (`head.py`), its title
    first; `unlisted` asks search engines not to index it; `foot` ends its body (`head.foot`);
    `side` the site's (`light`, `dark` or `both`, its sides script on every page: `opening`)."""
    sheets, used, filled = _laid(folder, shot)
    marked = [
        (mark, kept(folder, script.read_text(encoding="utf-8"), "text/javascript"))
        for mark, script in SCRIPTS.items()
        if mark in shot.html or (mark == SIDES and side == "both")
    ]
    scripts = [name for _, name in marked]
    every: list[str] = [*used, *scripts, *(own or [])]
    used = list(dict.fromkeys(every))
    prefix = up(address)
    linked = "".join(f'<link rel="stylesheet" href="{prefix}{ASSETS}/{s}">\n' for s in sheets)
    linked += "".join(
        f'<script src="{prefix}{ASSETS}/{s}"{"" if mark in AT_ONCE else " defer"}></script>\n'
        for mark, s in marked
    )
    doc = (
        f"<!doctype html>\n{opening(shot.lang, side)}"
        f"{head}{GENERATOR}{NOINDEX if unlisted else ''}{linked}"
        f"</head>\n<body>\n{filled(shot.html, f'{prefix}{ASSETS}/')}\n{foot}</body>\n</html>\n"
    )
    target = page_file(folder, address)
    _write(target, doc.encode())
    return target, used


def write_missing(
    folder: Path, shot: Snapshot, head: str, base: str, foot: str = "", side: str = "light"
) -> list[str]:
    """The site's missing page, `404.html` at its top, what a missing address is answered with
    (docs/library/sites/publishing-basics.md#a-missing-page): its files named from `base`, the path
    the site is served under (`/`, `/blog/`), as it's sent for any address; the names in `assets/`
    it uses."""
    sheets, used, filled = _laid(folder, shot)
    linked = "".join(f'<link rel="stylesheet" href="{base}{ASSETS}/{s}">\n' for s in sheets)
    doc = (
        f"<!doctype html>\n{opening(shot.lang, side)}"
        f"{head}{GENERATOR}{NOINDEX}{linked}"
        f"</head>\n<body>\n{filled(shot.html, f'{base}{ASSETS}/')}\n{foot}</body>\n</html>\n"
    )
    _write(folder / MISSING, doc.encode())
    return used


def write_redirect(folder: Path, address: str, to: str) -> Path:
    """A page at `address` that sends the reader on to `to`, both in the site."""
    where = html.escape(up(address) + to.lstrip("/"))
    doc = (
        '<!doctype html>\n<html>\n<head>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="refresh" content="0; url={where}">\n'
        f'<link rel="canonical" href="{where}">\n<meta name="robots" content="noindex">\n'
        f'</head>\n<body>\n<p><a href="{where}">{where}</a></p>\n</body>\n</html>\n'
    )
    target = page_file(folder, address)
    _write(target, doc.encode())
    return target


def set_unlisted(folder: Path, address: str, unlisted: bool) -> None:
    """The page at `address` asked not to be indexed, or no longer, without drawing it again."""
    target = page_file(folder, address)
    text = target.read_text(encoding="utf-8").replace(NOINDEX, "", 1)
    if unlisted:
        text = text.replace(GENERATOR, GENERATOR + NOINDEX, 1)
    _write(target, text.encode())


def remove_page(folder: Path, address: str) -> None:
    """The page at `address` removed, and the folders it leaves empty, up to the site's."""
    target = page_file(folder, address)
    if target.is_file():
        target.unlink()
    at = target.parent
    while at != folder and at.is_dir() and not any(at.iterdir()):
        at.rmdir()
        at = at.parent


def move_page(folder: Path, address: str, to: str) -> Path:
    """The page at `address` moved to `to`, the way to `assets/` it names changed for it."""
    source, target = page_file(folder, address), page_file(folder, to)
    text = source.read_text(encoding="utf-8")
    moved = NAMED.sub(lambda m: f"{up(to)}{ASSETS}/{m.group(2)}", text)
    canonical = re.compile(r'(<link rel="canonical" href="[^"]*?)' + re.escape(address) + '"')
    moved = canonical.sub(lambda m: f'{m.group(1)}{to}"', moved)
    _write(target, moved.encode())
    remove_page(folder, address)
    return target


def write_own(folder: Path, name: str, text: str | None) -> None:
    """One of the site's own files beside its pages (`feed.xml`, `search.json`) written, or
    with no text, removed."""
    target = folder / name
    if text is None:
        target.unlink(missing_ok=True)
    elif not target.is_file() or target.read_text(encoding="utf-8") != text:
        _write(target, text.encode())


def sweep(folder: Path, used: set[str]) -> None:
    """Every file in `assets/` no page uses removed, but for another write's file on its way in
    (a `.jig-tmp`, which its rename makes one of them)."""
    kept = folder / ASSETS
    if not kept.is_dir():
        return
    for f in kept.iterdir():
        if f.is_file() and f.name not in used and not f.name.endswith(".jig-tmp"):
            f.unlink()

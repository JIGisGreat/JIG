"""What Markdown leaves out of a DOCX or ODT
(docs/nodes/documents/word-documents.md#reading-documents), read from the document itself, for Read
Document's Left Out and the Document Viewer's Edit as Markdown
(docs/editors/document-viewer.md#edit-as-markdown): formatting set by hand rather than by a style,
comments, tracked changes, footnotes and endnotes, and text boxes. What a style gives isn't counted,
as Save as Document writes the Markdown back in the document's styles; nor is what Read Document
reads as Markdown (bold, italic, struck and monospaced text)."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from ..messages import Said

# In the order they're said.
KINDS = ("formatting", "comments", "changes", "notes", "boxes")

_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
_MOST = 512 * 1024 * 1024
_MONO = re.compile(r"courier|consolas|mono|menlo|monaco|lucida console", re.I)

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
# A run's own formatting Markdown has no way to say, and a paragraph's.
_RUN = {f"{_W}{k}" for k in ("color", "highlight", "u", "shd", "caps", "smallCaps")} | {
    f"{_W}{k}" for k in ("vertAlign", "spacing", "position", "emboss", "imprint", "outline")
}
_PARA = {f"{_W}{k}" for k in ("ind", "spacing", "shd", "pBdr")}
_CHANGES = {f"{_W}{k}" for k in ("ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange")}
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

_O = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
}
_S, _T, _FO = (f"{{{_O[k]}}}" for k in ("style", "text", "fo"))
# An automatic style's properties that are formatting set by hand, each with what it is when
# it isn't (None: anything is).
_SET = {
    f"{_FO}color": None,
    f"{_FO}font-size": None,
    f"{_FO}background-color": "transparent",
    f"{_S}text-underline-style": "none",
    f"{_FO}font-variant": "normal",
    f"{_FO}text-transform": "none",
    f"{_S}text-position": None,
    f"{_FO}letter-spacing": "normal",
    f"{_FO}text-align": "start",
    f"{_FO}margin-left": None,
    f"{_FO}margin-right": None,
    f"{_FO}margin-top": None,
    f"{_FO}margin-bottom": None,
    f"{_FO}text-indent": None,
    f"{_FO}line-height": None,
    f"{_FO}border": "none",
}


class LeftOutError(Said, ValueError):
    pass


def left_out(path: Path) -> list[dict[str, str | int]]:
    """What Markdown leaves out of the DOCX or ODT at `path`, each `{"what", "count"}` that
    there's any of, in `KINDS`' order: `formatting` (paragraphs with any), `comments`,
    `changes` (tracked), `notes` (footnotes and endnotes) and `boxes` (text boxes)."""
    try:
        with zipfile.ZipFile(path) as z:
            found = _docx(z) if path.suffix.lower() == ".docx" else _odt(z)
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError, OSError) as e:
        raise LeftOutError("{name} isn't a document JIG can read", name=path.name) from e
    return [{"what": k, "count": found[k]} for k in KINDS if found.get(k)]


def _xml(z: zipfile.ZipFile, name: str) -> etree._Element | None:
    if name not in z.namelist():
        return None
    if z.getinfo(name).file_size > _MOST:
        raise KeyError(name)
    return etree.fromstring(z.read(name), _PARSER)


# ── DOCX ─────────────────────────────────────────────────────────────────────


def _docx(z: zipfile.ZipFile) -> dict[str, int]:
    body = _xml(z, "word/document.xml")
    if body is None:
        raise KeyError("word/document.xml")
    # What Word writes twice for older readers is counted once.
    for old in list(body.iter(_FALLBACK)):
        old.getparent().remove(old)
    look = _Look(z)
    found = {
        "formatting": sum(1 for p in body.iter(f"{_W}p") if _formatted(p, look)),
        "changes": _changes(body),
        "boxes": sum(1 for _ in body.iter(f"{_W}txbxContent")),
    }
    comments = _xml(z, "word/comments.xml")
    found["comments"] = sum(1 for _ in comments.iter(f"{_W}comment")) if comments is not None else 0
    notes = 0
    for part, tag in (("word/footnotes.xml", "footnote"), ("word/endnotes.xml", "endnote")):
        tree = _xml(z, part)
        if tree is not None:  # a separator has a type; a note hasn't
            notes += sum(1 for n in tree.iter(f"{_W}{tag}") if n.get(f"{_W}type") is None)
    found["notes"] = notes
    return found


def _changes(body: etree._Element) -> int:
    """Tracked changes, as Word lists them: a paragraph inserted or deleted with its text is one,
    though its mark and its text are marked apart."""
    count = 0
    for el in body.iter(*_CHANGES):
        props = el.getparent()
        holder = props.getparent() if props is not None else None
        if (
            props is not None
            and props.tag == f"{_W}rPr"
            and holder is not None
            and holder.tag == f"{_W}pPr"
        ):
            p = holder.getparent()
            if p is not None and any(c.tag == el.tag for c in p):
                continue
        count += 1
    return count


class _Look:
    """The font and size a paragraph's or a character style gives a run, so one Word writes
    again as the style has it (after a paste, say) isn't counted as set by hand."""

    def __init__(self, z: zipfile.ZipFile) -> None:
        self.theme: dict[str, str] = {}
        theme = _xml(z, "word/theme/theme1.xml")
        for kind in ("major", "minor"):
            latin = theme.find(f".//{_A}{kind}Font/{_A}latin") if theme is not None else None
            if latin is not None and latin.get("typeface"):
                self.theme[kind] = latin.get("typeface", "")
        self.styles: dict[str, tuple[str | None, str | None, str | None]] = {}
        self.default: str | None = None
        self.base: tuple[str | None, str | None] = (None, None)
        styles = _xml(z, "word/styles.xml")
        if styles is None:
            return
        defaults = styles.find(f"{_W}docDefaults/{_W}rPrDefault/{_W}rPr")
        if defaults is not None:
            self.base = self.props(defaults)
        for st in styles.iter(f"{_W}style"):
            sid = st.get(f"{_W}styleId")
            if not sid:
                continue
            if st.get(f"{_W}type") == "paragraph" and st.get(f"{_W}default") in ("1", "true"):
                self.default = sid
            based = st.find(f"{_W}basedOn")
            rpr = st.find(f"{_W}rPr")
            font, size = self.props(rpr) if rpr is not None else (None, None)
            self.styles[sid] = (based.get(f"{_W}val") if based is not None else None, font, size)

    def font(self, fonts: etree._Element) -> str | None:
        """A run's font, named or the theme's."""
        named = fonts.get(f"{_W}ascii") or fonts.get(f"{_W}hAnsi")
        if named:
            return named
        themed = fonts.get(f"{_W}asciiTheme") or fonts.get(f"{_W}hAnsiTheme") or ""
        return self.theme.get(themed[:5])

    def props(self, rpr: etree._Element) -> tuple[str | None, str | None]:
        fonts, size = rpr.find(f"{_W}rFonts"), rpr.find(f"{_W}sz")
        return (
            self.font(fonts) if fonts is not None else None,
            size.get(f"{_W}val") if size is not None else None,
        )

    def of(
        self, sid: str | None, under: tuple[str | None, str | None]
    ) -> tuple[str | None, str | None]:
        """What style `sid` gives, over `under`: its own, else the styles it's based on."""
        font = size = None
        seen: set[str] = set()
        while sid and sid not in seen and sid in self.styles:
            seen.add(sid)
            sid, f, s = self.styles[sid]
            font, size = font or f, size or s
        return (font or under[0], size or under[1])


def _formatted(p: etree._Element, look: _Look) -> bool:
    """Whether a paragraph has formatting of its own, or a run in it has."""
    props = p.find(f"{_W}pPr")
    pstyle = props.find(f"{_W}pStyle") if props is not None else None
    styled = look.of(pstyle.get(f"{_W}val") if pstyle is not None else look.default, look.base)
    if props is not None:
        for child in props:
            if child.tag in _PARA:
                return True
            if child.tag == f"{_W}jc" and child.get(f"{_W}val") not in ("left", "start"):
                return True
    for r in p.iter(f"{_W}r"):
        rpr = r.find(f"{_W}rPr")
        if rpr is None:
            continue
        rstyle = rpr.find(f"{_W}rStyle")
        font, size = look.of(rstyle.get(f"{_W}val"), styled) if rstyle is not None else styled
        for child in rpr:
            if child.tag in _RUN and child.get(f"{_W}val") not in ("none", "auto"):
                return True
            if child.tag == f"{_W}sz" and child.get(f"{_W}val") != size:
                return True
            if child.tag == f"{_W}rFonts":
                named = look.font(child)
                if named and named != font and not _MONO.search(named):
                    return True
    return False


# ── ODT ──────────────────────────────────────────────────────────────────────


def _odt(z: zipfile.ZipFile) -> dict[str, int]:
    content = _xml(z, "content.xml")
    if content is None:
        raise KeyError("content.xml")
    automatic = content.find("office:automatic-styles", _O)
    hand = set()
    for style in automatic if automatic is not None else ():
        if style.tag == f"{_S}style" and _hand_set(style):
            hand.add(style.get(f"{_S}name", ""))
    body = content.find("office:body/office:text", _O)
    if body is None:
        raise KeyError("office:text")
    formatted = 0
    for tag in ("p", "h"):
        for p in body.iter(f"{_T}{tag}"):
            if p.get(f"{_T}style-name") in hand or any(
                s.get(f"{_T}style-name") in hand for s in p.iter(f"{_T}span")
            ):
                formatted += 1
    return {
        "formatting": formatted,
        "comments": sum(1 for _ in body.iter(f"{{{_O['office']}}}annotation")),
        "changes": sum(1 for _ in body.iter(f"{_T}changed-region")),
        "notes": sum(1 for _ in body.iter(f"{_T}note")),
        "boxes": sum(1 for _ in body.iter(f"{{{_O['draw']}}}text-box")),
    }


def _hand_set(style: etree._Element) -> bool:
    for props in style:
        if props.tag not in (f"{_S}text-properties", f"{_S}paragraph-properties"):
            continue
        for name, value in props.attrib.items():
            if name in _SET and value != _SET[name]:
                if name == f"{_FO}text-align" and value == "left":
                    continue
                return True
            if name == f"{_S}font-name" and not _MONO.search(value):
                return True
    return False

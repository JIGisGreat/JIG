"""JIG's own documentation, built in (docs/editors/docs.md#the-docs): every page of `docs/` and
the setup guides, read from where the engine runs, as the docs site has them
(`scripts/release/docs.mjs`). A source tree reads the repository's; the image has them beside
the engine, as a source tree does; and the package carries a copy (`manual/`, put in as it's
built, docs/architecture/deployment/releases.md#the-package).

A doc set is a folder whose pages are named by their path in it (`docs/editors/window/README.md`),
so the user's own manuals can be another (`9bfe`). Pages are read when asked for and kept until
their file changes. Their links are given as paths in the set, and their headings GitHub's
anchors, as the docs site makes them, so `docs/editors/window/workspaces.md#areas` is the same place
in the code's references, the site and here. A long page is a folder of pages, its README the
overview the others come under (docs/CLAUDE.md#a-page-or-a-folder)."""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from . import version

# The map of every page, the set's first page.
MAP = "docs/README.md"
# The setup guides, after the map, as the docs site's front pages.
GUIDES = ("install/README.md", "install/native.md")
# How the docs are written, for whoever writes them (`docs/CLAUDE.md`): not a page of the set.
GUIDE = "CLAUDE.md"

_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_TAG = re.compile(r"<[^>]*>")
_EMPHASIS = re.compile(r"(\*{1,3}|_{1,3})(\S(?:.*?\S)?)\1")
_CODE = re.compile(r"(`+)(.*?)\1")
_TARGET = re.compile(r"(\]\()(<[^>]*>|[^)\s]+)")
_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
_ROW = re.compile(r"^\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")
_CELL_LINK = re.compile(r"^\[[^\]]*\]\(([^)#]+)[^)]*\)$")
_GROUP = re.compile(r"^\*\*(.+)\*\*$")


@dataclass(frozen=True)
class Heading:
    depth: int
    text: str
    anchor: str
    # Where it is in the page's lines.
    line: int

    def plain(self) -> dict[str, int | str]:
        return {"depth": self.depth, "text": self.text, "anchor": self.anchor}


@dataclass(frozen=True)
class Section:
    """A heading's own text, down to the next heading of any depth, as search finds it: its
    anchor and words (the title's for the text before the first heading), and its Markdown."""

    anchor: str
    name: str
    text: str


@dataclass(frozen=True)
class Page:
    path: str
    title: str
    # Its lines, links made paths in the set.
    lines: tuple[str, ...]
    headings: tuple[Heading, ...]

    def sections(self) -> list[Section]:
        """Its sections in order, each heading's text apart from those under it, so none
        repeats another's; those with no text left out."""
        marks = [(-1, "", self.title), *((h.line, h.anchor, h.text) for h in self.headings)]
        ends = [line for line, _, _ in marks[1:]] + [len(self.lines)]
        out = []
        for (line, at, name), end in zip(marks, ends, strict=True):
            text = "\n".join(self.lines[line + 1 : end]).strip()
            if text:
                out.append(Section(at, name, text))
        return out


def plain(text: str) -> str:
    """A heading's text as it reads: links and pictures their words, code and emphasis bare."""
    text = _CODE.sub(lambda m: m.group(2).strip(), text)
    text = _IMAGE.sub(r"\1", text)
    text = _LINK.sub(r"\1", text)
    text = _TAG.sub("", text)
    return _EMPHASIS.sub(r"\2", text).strip()


def anchor(text: str, seen: dict[str, int]) -> str:
    """GitHub's anchor for a heading's plain text: lower case, punctuation dropped, spaces made
    hyphens, and `-1`, `-2`… after a repeat, as `docs.mjs`'s `slug` makes them."""
    base = re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text.lower()))
    count = seen.get(base, 0)
    seen[base] = count + 1
    return f"{base}-{count}" if count else base


def _outside_code(lines: list[str]) -> list[bool]:
    """Whether each line is outside a fenced block (a fence's own lines are inside)."""
    outside, fence = [], ""
    for line in lines:
        found = _FENCE.match(line)
        if fence:
            outside.append(False)
            if found and found.group(1)[0] == fence[0] and len(found.group(1)) >= len(fence):
                fence = ""
        elif found:
            outside.append(False)
            fence = found.group(1)
        else:
            outside.append(True)
    return outside


def link_target(href: str, page: str) -> str:
    """A link in `page` as a path in the set, its anchor kept: `../graph/groups.md#zones` in
    `docs/editors/node-editor/README.md` is `docs/graph/groups.md` with it, and `#zones` is `page`
    with it. The web, mail, absolute paths and what's above the set are left as they are."""
    bare = href[1:-1] if href.startswith("<") else href
    if not bare or _SCHEME.match(bare) or bare.startswith("/"):
        return href
    if bare.startswith("#"):
        return page + bare
    path, mark, at = bare.partition("#")
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(page), path))
    if joined.startswith(".."):
        return href
    if path.endswith("/"):
        joined += "/"
    return joined + mark + at


def _with_targets(line: str, page: str) -> str:
    parts = re.split(r"(`+[^`]*`+)", line)
    for i in range(0, len(parts), 2):
        parts[i] = _TARGET.sub(lambda m: m.group(1) + link_target(m.group(2), page), parts[i])
    return "".join(parts)


def read_page(path: str, text: str) -> Page:
    """A page's headings, title (its first heading) and lines, links made paths in the set."""
    lines = text.splitlines()
    outside = _outside_code(lines)
    seen: dict[str, int] = {}
    headings: list[Heading] = []
    for i, line in enumerate(lines):
        if not outside[i]:
            continue
        lines[i] = _with_targets(line, path)
        found = _HEADING.match(line)
        if found:
            words = plain(found.group(2))
            headings.append(Heading(len(found.group(1)), words, anchor(words, seen), i))
    title = next((h.text for h in headings if h.depth == 1), posixpath.basename(path))
    return Page(path, title, tuple(lines), tuple(headings))


def _in_set(path: str) -> bool:
    """Whether a path names a page a set can have, never one outside its folder."""
    parts = path.split("/")
    if path in (MAP, *GUIDES):
        return True
    if parts[-1] == GUIDE:
        return False
    return parts[0] == "docs" and path.endswith(".md") and ".." not in parts and "" not in parts


class DocSet:
    """The pages in a folder: the map, the guides, then every page of `docs/`."""

    def __init__(self, root: Path):
        self.root = root
        self._kept: dict[str, tuple[tuple[int, int], Page]] = {}
        self._lock = Lock()

    def paths(self) -> list[str]:
        docs = self.root / "docs"
        found = sorted(
            p.relative_to(self.root).as_posix()
            for p in docs.rglob("*.md")
            if p.is_file() and p.name != GUIDE
        )
        first = [p for p in (MAP, *GUIDES) if (self.root / p).is_file()]
        return first + [p for p in found if p not in first]

    def find(self, name: str) -> str | None:
        """The page a name means: its path in the set, or without `docs/` or `.md`, as the code
        and the docs refer to them; an anchor after it is left out. A page that became a folder
        (`editors/window.md`) is its overview, the anchor lost with the page's headings.
        None if there's none."""
        name = name.strip().partition("#")[0].strip().removeprefix("./").strip("/")
        paths = set(self.paths())
        for each in (name, f"{name}.md", f"docs/{name}", f"docs/{name}.md"):
            if each in paths:
                return each
        # A folder is its overview, its README (docs/CLAUDE.md#a-page-or-a-folder).
        bare = name.removesuffix(".md")
        for each in (f"{name}/README.md", f"docs/{name}/README.md"):
            if each in paths and each != MAP:
                return each
        # So does an old page's name, now a folder's (a saved area, a `doc:` key, a Read Doc name).
        if bare != name:
            for each in (f"{bare}/README.md", f"docs/{bare}/README.md"):
                if each in paths and each != MAP:
                    return each
        return None

    def overview(self, path: str) -> str:
        """The overview a page comes under, its folder's README (the folder's above it, for an
        overview), or empty: a long page made a folder of pages (docs/CLAUDE.md#a-page-or-a-folder).
        `docs/` itself is the map's, which nothing comes under."""
        folder = posixpath.dirname(path)
        if posixpath.basename(path) == "README.md":
            folder = posixpath.dirname(folder)
        if not folder.startswith("docs/"):
            return ""
        above = f"{folder}/README.md"
        return above if (self.root / above).is_file() else ""

    def page(self, path: str) -> Page:
        """A page, read again only once its file has changed. KeyError for none."""
        file = self.root / path
        if not _in_set(path) or not file.is_file():
            raise KeyError(path)
        stat = file.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        with self._lock:
            kept = self._kept.get(path)
            if kept and kept[0] == stamp:
                return kept[1]
        page = read_page(path, file.read_text(encoding="utf-8"))
        with self._lock:
            self._kept[path] = (stamp, page)
        return page

    def groups(self) -> list[dict]:
        """Every page in the map's groups, in its order: the map and the guides first with the
        pages before its first group, then each group, and any page it doesn't list last. Each
        page names the overview it comes under (`overview`, empty for none); one the map leaves
        out whose overview it lists goes after that overview's pages instead."""
        groups: list[dict] = [{"name": "", "pages": []}]
        listed: set[str] = set()

        def add(path: str, into: dict, covers: str = "", status: str = "") -> None:
            if path in listed or not _in_set(path) or not (self.root / path).is_file():
                return
            listed.add(path)
            title = self.page(path).title
            entry = {"path": path, "title": title, "covers": covers, "status": status}
            entry["overview"] = self.overview(path)
            into["pages"].append(entry)

        for path in (MAP, *GUIDES):
            add(path, groups[0])
        for name, covers, status in self._map_rows():
            group = _GROUP.match(name)
            target = _CELL_LINK.match(name)
            if group and not covers:
                groups.append({"name": plain(group.group(1)), "pages": []})
            elif target:
                # The map's links are paths in the set already, as its lines are read.
                add(target.group(1), groups[-1], plain(covers), plain(status))
        # A folder's README before its pages, so a page finds its overview listed.
        for path in sorted(self.paths(), key=lambda p: (not p.endswith("/README.md"), p)):
            if path not in listed and self._under_listed(path, groups, listed):
                continue
            add(path, groups[0])
        return [g for g in groups if g["pages"]]

    def _under_listed(self, path: str, groups: list[dict], listed: set[str]) -> bool:
        """A page the map leaves out put after its overview's pages, when the map lists that
        overview; False when it doesn't. The overview's pages are those after it that come
        under it, however deep, walked with a set rather than up each one's overviews."""
        above = self.overview(path)
        if not above or above not in listed or not (self.root / path).is_file():
            return False
        for group in groups:
            pages = group["pages"]
            at = next((i for i, p in enumerate(pages) if p["path"] == above), None)
            if at is None:
                continue
            family = {above}
            end = at + 1
            while end < len(pages) and pages[end]["overview"] in family:
                family.add(pages[end]["path"])
                end += 1
            listed.add(path)
            page = {"path": path, "title": self.page(path).title, "covers": "", "status": ""}
            page["overview"] = above
            pages.insert(end, page)
            return True
        return False

    def _map_rows(self) -> list[tuple[str, str, str]]:
        if not (self.root / MAP).is_file():
            return []
        rows = []
        for line in self.page(MAP).lines:
            found = _ROW.match(line)
            if found and not set(found.group(1)) <= {"-", ":", " "}:
                rows.append((found.group(1), found.group(2), found.group(3)))
        return rows


def where() -> Path:
    """Where JIG's own docs are: the repository's, as a source tree and the image have them,
    else the package's `manual/`."""
    if (version.REPO / MAP).is_file():
        return version.REPO
    return version.PACKAGED / "manual"


# JIG's own, read through `Operations` (tests may point it at others).
JIG = DocSet(where())

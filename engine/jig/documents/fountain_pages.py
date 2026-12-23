"""A screenplay's pages as printed (docs/editors/text-editor/fountain.md#pages), for Reading and
Make PDF alike, so they break on the same lines: 12-point Courier on US Letter, ten characters an
inch and six lines, 55 lines a page between the margins. On A4, as screenwriting programs have it,
the margins are the same in inches and its extra height holds 4 more lines; its narrower width takes
from the right margin, the lines as wide (`PAPERS`).

Each printed line is a list of `Piece`s placed by column from the left margin (1.5 inches in),
so a renderer only has to put each piece at `at` tenths of an inch: one piece on most lines,
two on a line of dual dialogue, and a scene number in each margin. Sections, synopses, notes
and the boneyard aren't printed.

Where a page breaks: an element doesn't start at the bottom with less than two of its lines
there, nor leave fewer than two for the next page; a scene heading is never last on a page, nor
are two in a row parted; dialogue split across pages ends with (MORE) and goes on under the
character's name with (CONT'D); a parenthetical stays with the dialogue after it; dual dialogue
isn't split."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import zip_longest

from .fountain import Element, Script, parse, scene_numbers
from .fountain_emphasis import Line
from .fountain_wrap import wrap

LINES = 55
# The lines a page of each paper holds: A4 is 0.69 inches taller than Letter.
PAPERS = {"letter": LINES, "a4": LINES + 4}
WIDTH = 60  # action's, 1.5 inches in to 1 inch from the edge

# Where each element's lines start and how wide they are, in characters. Live Preview's CSS has
# them too (src/lib/editors/text/fountain-live.ts), tested against these.
PLACES = {
    "scene_heading": (0, WIDTH),
    "action": (0, WIDTH),
    "transition": (0, WIDTH),
    "centred": (0, WIDTH),
    "character": (22, 38),
    "parenthetical": (16, 25),
    "dialogue": (10, 35),
    "lyrics": (10, 35),
}
# Dual dialogue's two columns, and each element's place in one.
DUAL_COLUMNS = (0, 31)
DUAL_PLACES = {"character": (8, 21), "parenthetical": (3, 24), "dialogue": (0, 29)}
DUAL_PLACES["lyrics"] = DUAL_PLACES["dialogue"]
SPEECH = {"dialogue", "parenthetical", "lyrics"}
UNPRINTED = {"section", "synopsis"}
NUMBER_AT = (-6, WIDTH + 2)  # a scene number's, in each margin


@dataclass
class Piece:
    at: int  # the column it starts at, from the left margin; less than 0 in the margin
    kind: str  # its element's, or "more" and "scene_number"
    spans: Line
    source: int  # the source line it's from

    def to_dict(self) -> dict:
        return {"at": self.at, "kind": self.kind, "spans": self.spans, "source": self.source}


Row = list[Piece]  # a printed line; [] is a blank one


@dataclass
class Page:
    number: int
    lines: list[Row]


@dataclass
class TitlePage:
    """Title, Credit, Author and Source centred; Contact and Notes at the bottom left; Draft
    date, Revision and Copyright at the bottom right. Each group is parted by a blank line."""

    centre: list[Line] = field(default_factory=list)
    left: list[Line] = field(default_factory=list)
    right: list[Line] = field(default_factory=list)


@dataclass
class Screenplay:
    title: TitlePage | None
    pages: list[Page]
    name: str = ""  # the title page's Title, as plain text

    def to_dict(self) -> dict:
        title = self.title
        return {
            "title": None if title is None else vars(title),
            "pages": [
                {"number": p.number, "lines": [[x.to_dict() for x in row] for row in p.lines]}
                for p in self.pages
            ],
            "count": len(self.pages),
        }


def screenplay(text: str, lines: int = LINES, numbered: bool = False) -> Screenplay:
    """`text`'s pages, each `lines` long, each scene `numbered` if asked, a number written on a
    heading kept (`scene_numbers`)."""
    script = parse(text)
    if numbered:
        headings = [e for e in script.elements if e.kind == "scene_heading"]
        for e, number in zip(headings, scene_numbers([e.number for e in headings]), strict=True):
            e.number = number
    title = script.title_value("title") or []
    name = " ".join(" ".join("".join(t for t, _ in line).split()) for line in title).strip()
    return Screenplay(_title_page(script), _paged(_blocks(script), lines), name)


TITLE_GROUPS = {
    "centre": (("title",), ("credit",), ("author", "authors"), ("source",)),
    "left": (("contact", "contact info"), ("notes",)),
    "right": (("draft date", "date"), ("revision",), ("copyright",)),
}


def _title_page(script: Script) -> TitlePage | None:
    page = TitlePage()
    for side, groups in TITLE_GROUPS.items():
        out: list[Line] = getattr(page, side)
        for keys in groups:
            found = [line for k in keys for line in (script.title_value(k) or [])]
            if found and out:
                out.append([])
            for line in found:
                out.extend(wrap(line, WIDTH))
    return page if page.centre or page.left or page.right else None


@dataclass
class _Block:
    kind: str  # "action", "speech", "dual", "heading", "break" or "other"
    rows: list[Row]
    keep: bool = False  # a scene heading, kept on a page with the next block's first lines
    speech: list[Element] = field(default_factory=list)  # a speech's, to pair it


def _blocks(script: Script) -> list[_Block]:
    """The printed elements, a speech (a character and what they say) as one block, and two
    speeches of dual dialogue as one."""
    blocks: list[_Block] = []
    els = [e for e in script.elements if e.kind not in UNPRINTED]
    i = 0
    while i < len(els):
        e = els[i]
        if e.kind == "character":
            j = i + 1
            while j < len(els) and els[j].kind in SPEECH and _touching(script, els[j - 1], els[j]):
                j += 1
            speech = els[i:j]
            left = blocks[-1].speech[:1] if blocks else []
            if e.dual == "right" and left and left[0].dual == "left":
                blocks[-1] = _Block("dual", _dual(blocks[-1].speech, speech))
                i = j
                continue
            blocks.append(_Block("speech", _lay(speech, PLACES), speech=speech))
            i = j
            continue
        if e.kind == "page_break":
            blocks.append(_Block("break", []))
        elif e.kind == "scene_heading":
            blocks.append(_Block("heading", _lay([e], PLACES), keep=True))
        else:
            blocks.append(_Block("action" if e.kind == "action" else "other", _lay([e], PLACES)))
        i += 1
    return blocks


def _touching(script: Script, a: Element, b: Element) -> bool:
    return "blank" not in script.kinds[a.last + 1 : b.first]


def _lay(els: list[Element], places: dict[str, tuple[int, int]], column: int = 0) -> list[Row]:
    rows: list[Row] = []
    for e in els:
        at, width = places[e.kind]
        for k, (line, source) in enumerate(zip(e.lines, e.at, strict=True)):
            if e.kind == "character" and e.extension:
                line = [*line, (f" {e.extension}", "")]
            for n, part in enumerate(wrap(line, width)):
                size = sum(len(t) for t, _ in part)
                x = at
                if e.kind == "transition":
                    x = at + width - size
                elif e.kind == "centred":
                    x = at + (width - size) // 2
                row = [Piece(column + x, e.kind, part, source)]
                if e.kind == "scene_heading" and e.number and k == n == 0:
                    number = [(e.number, "")]
                    row.insert(0, Piece(NUMBER_AT[0], "scene_number", number, source))
                    row.append(Piece(NUMBER_AT[1], "scene_number", number, source))
                rows.append(row)
    return rows


def _dual(left: list[Element], right: list[Element]) -> list[Row]:
    """Two speeches side by side, each in its column."""
    a = _lay(left, DUAL_PLACES, DUAL_COLUMNS[0])
    b = _lay(right, DUAL_PLACES, DUAL_COLUMNS[1])
    return [[*x, *y] for x, y in zip_longest(a, b, fillvalue=[])]


def _least(blocks: list[_Block], i: int) -> int:
    """The fewest lines `blocks[i]` needs at the foot of a page to start there: a scene heading
    with the least of what follows it (another heading with what follows that), anything else
    as `_fewest`."""
    total = 0
    while blocks[i].keep:
        total += len(blocks[i].rows)
        if i + 1 == len(blocks) or blocks[i + 1].kind == "break":
            return total
        total += 1  # the blank line between
        i += 1
    return total + _fewest(blocks[i])


def _fewest(b: _Block) -> int:
    """The fewest of a block's lines that can start a page's last element: two of action, a
    character's name and at least two lines with (MORE) after them, the last not a
    parenthetical (as `_split` takes them), all of anything else."""
    rows = b.rows
    if b.kind == "action" and len(rows) >= 4:
        return 2
    if b.kind == "speech":
        k = 3
        while k <= len(rows) - 2 and rows[k - 1][0].kind == "parenthetical":
            k += 1
        if k <= len(rows) - 2:
            return k + 1
    return len(rows)


def _split(b: _Block, room: int) -> tuple[list[Row], _Block] | None:
    """What of `b` goes in `room` lines at the bottom of a page and what's left, if it can be
    split there."""
    rows = b.rows
    if b.kind == "action":
        k = min(room, len(rows) - 2)
        return (rows[:k], _Block("action", rows[k:])) if k >= 2 else None
    if b.kind != "speech":
        return None
    k = min(room - 1, len(rows) - 2)  # a line for (MORE)
    while k > 1 and rows[k - 1][0].kind == "parenthetical":
        k -= 1
    if k < 3:
        return None
    name = rows[0][0]
    more = Piece(name.at, "more", [("(MORE)", "")], rows[k - 1][0].source)
    said = "".join(t for t, _ in name.spans)
    spans = name.spans if "CONT'D" in said.upper() else [*name.spans, (" (CONT'D)", "")]
    again = [Piece(name.at, "character", spans, name.source)]
    return [*rows[:k], [more]], _Block("speech", [again, *rows[k:]])


def _paged(blocks: list[_Block], lines: int) -> list[Page]:
    pages: list[Page] = []
    rows: list[Row] = []

    def turn() -> None:
        nonlocal rows
        pages.append(Page(len(pages) + 1, rows))
        rows = []

    for i, b in enumerate(blocks):
        if b.kind == "break":
            if rows:
                turn()
            continue
        while True:
            gap = 1 if rows else 0
            room = lines - len(rows) - gap
            need = _least(blocks, i) if b.keep else len(b.rows)
            if need <= room or (not rows and b.keep):
                rows += [[]] * gap + b.rows
                break
            cut = _split(b, room) if not b.keep else None
            if cut is None and not rows:  # longer than a page and can't be split: cut anyway
                cut = b.rows[:lines], _Block(b.kind, b.rows[lines:])
            if cut is not None:
                rows += [[]] * gap + cut[0]
                b = cut[1]
            turn()
    if rows:
        turn()
    return pages

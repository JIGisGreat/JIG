"""A screenplay's PDF (docs/nodes/documents/pdfs.md#making-pdfs): its pages as `fountain_pages`
pages them, written as Typst that puts each piece of a line where it says, in Courier Prime, as
Reading draws them (src/lib/editors/text/ScreenplayPages.svelte). Sizes are in points: a character
is 7.2 wide (ten an inch), a line 12 high (six an inch), the text 1.5 inches from the left edge and
an inch from the top, so its right edge is an inch from Letter's and 0.77 from A4's."""

from __future__ import annotations

import tempfile
from pathlib import Path

from .fountain_emphasis import Line
from .fountain_pages import PAPERS, WIDTH, Screenplay, screenplay
from .to_typst import compile_pdf
from .to_typst import typst_string as string

# Typst's names for the papers, and their heights in points.
PAPER_NAMES = {"letter": "us-letter", "a4": "a4"}
HEIGHTS = {"letter": 792.0, "a4": 841.89}
CHARACTER, LINE, INCH = 7.2, 12.0, 72.0
LEFT, TOP = 1.5 * INCH, INCH
RIGHT = LEFT + WIDTH * CHARACTER  # where the text ends
# Courier Prime, else a Courier with its widths, else a monospaced font the computer has.
FONTS = ("Courier Prime", "Courier New", "Liberation Mono", "DejaVu Sans Mono")
# Where the title page's centre starts, as Reading has it.
TITLE_TOP = 22 * LINE


def screenplay_pdf(
    text: str, paper: str = "letter", title: str = "", numbered: bool = False
) -> bytes:
    """The PDF of `text`, a script, on `paper` (a key of `PAPERS`): titled `title`, else its
    title page's Title, its scenes `numbered` if asked."""
    play = screenplay(text, PAPERS[paper], numbered)
    source = screenplay_source(play, paper, title or play.name)
    with tempfile.TemporaryDirectory(prefix="jig-typst-") as empty:
        return compile_pdf(source.encode("utf-8"), Path(empty))


def screenplay_source(play: Screenplay, paper: str, title: str = "") -> str:
    """The Typst that lays `play` out on `paper`, a page of it each."""
    fonts = "(" + ", ".join(string(f) for f in FONTS) + ")"
    out = [
        f"#set document(title: {string(title)})" if title else "",
        f'#set page(paper: "{PAPER_NAMES[paper]}", margin: 0pt)',
        f'#set text(font: {fonts}, size: 12pt, lang: "en", hyphenate: false, '
        'top-edge: "ascender", bottom-edge: "descender")',
        # A line's piece at x, y; one in a box `w` wide, aligned in it.
        "#let at(x, y, c) = place(top + left, dx: x * 1pt, dy: y * 1pt, c)",
        "#let in-box(x, y, w, a, c) = at(x, y, box(width: w * 1pt, align(a, c)))",
    ]
    height = HEIGHTS[paper]
    if play.title:
        t = play.title
        lines = [_in_box(LEFT, TITLE_TOP + i * LINE, "center", x) for i, x in enumerate(t.centre)]
        lines += _foot(t.left, height, "left") + _foot(t.right, height, "right")
        out.append(_page([x for x in lines if x]))
    for page in play.pages:
        # From the second, its number half an inch down, ending where the text does.
        number = [(f"{page.number}.", "")]
        lines = [_in_box(LEFT, TOP / 2, "right", number)] if page.number > 1 else []
        for i, row in enumerate(page.lines):
            y = _pt(TOP + i * LINE)
            for p in row:
                spans = _spans(p.spans, p.kind == "scene_heading")
                lines.append(f"#at({_pt(LEFT + p.at * CHARACTER)}, {y}, {spans})")
        out.append(_page(lines))
    return "\n".join(x for x in out if x) + "\n"


def _foot(lines: list[Line], height: float, align: str) -> list[str]:
    """A title page's group at the foot, its last line an inch from the bottom."""
    top = height - INCH - len(lines) * LINE
    return [_in_box(LEFT, top + i * LINE, align, x) for i, x in enumerate(lines)]


def _in_box(x: float, y: float, align: str, line: Line) -> str:
    """A line in the text's width, aligned in it; nothing for a blank one."""
    if not any(text for text, _ in line):
        return ""
    return f"#in-box({_pt(x)}, {_pt(y)}, {_pt(RIGHT - LEFT)}, {align}, {_spans(line)})"


def _page(lines: list[str]) -> str:
    return "#page[\n" + "\n".join(lines) + "\n]"


def _spans(line: Line, bold: bool = False) -> str:
    """A line's runs as Typst's code, each in its styles: as strings, so their spaces are kept
    (markup would join them) and nothing in them is read as markup. A line is never broken, as
    the page is wider than any."""
    pieces = []
    for text, style in line:
        if not text:
            continue
        args = []
        if bold or "b" in style:
            args.append('weight: "bold"')
        if "i" in style:
            args.append('style: "italic"')
        run = f"text({', '.join([*args, string(text)])})"
        pieces.append(f"underline({run})" if "u" in style else run)
    return "[" + "".join(f"#{p}" for p in pieces) + "]" if pieces else "[]"


def _pt(n: float) -> str:
    return f"{n:.2f}".rstrip("0").rstrip(".")

"""A screenplay's pages as printed (docs/editors/text-editor/fountain.md#pages)."""

import re
import time
from pathlib import Path

from fastapi.testclient import TestClient

from jig.app import create_app
from jig.documents.fountain_pages import LINES, NUMBER_AT, PLACES, WIDTH, Page, screenplay
from jig.documents.fountain_wrap import wrap
from jig.paths import Paths


def text(row) -> str:
    """A printed line as it would look, each piece at its column (the margin's at 8)."""
    out = ""
    for p in row:
        out = out.ljust(p.at + 8) + "".join(t for t, _ in p.spans)
    return out.rstrip()


def kinds(page: Page) -> list[str]:
    return [row[-1].kind if row else "" for row in page.lines]


def test_wrapped_at_spaces_with_emphasis_kept():
    line = [("one two ", ""), ("three four", "b"), (" five", "")]
    assert wrap(line, 12) == [
        [("one two", "")],
        [("three four", "b")],
        [("five", "")],
    ]
    assert wrap([("x" * 25, "")], 10) == [[("x" * 10, "")], [("x" * 10, "")], [("x" * 5, "")]]
    assert wrap([("    indented words here", "")], 12) == [
        [("    indented", "")],
        [("words here", "")],
    ]
    assert wrap([], 10) == [[]]


def test_each_element_placed():
    pages = screenplay(
        "EXT. PATIO - DAY #1A#\n\nA hot day.\n\nSTEEL (O.S.)\nBeer's ready!\n(beat)\n"
        "Cold.\n\nCUT TO:\n\n> THE END <\n"
    ).pages
    lines = [text(row) for row in pages[0].lines]
    assert lines == [
        "  1A    EXT. PATIO - DAY".ljust(8 + WIDTH + 2) + "1A",
        "",
        "        A hot day.",
        "",
        " " * 30 + "STEEL (O.S.)",
        " " * 18 + "Beer's ready!",
        " " * 24 + "(beat)",
        " " * 18 + "Cold.",
        "",
        " " * (8 + WIDTH - 7) + "CUT TO:",
        "",
        " " * (8 + (WIDTH - 7) // 2) + "THE END",
    ]


def test_scenes_numbered_when_asked_a_written_number_kept():
    script = "INT. A - DAY\n\nOne.\n\nINT. B - DAY #7#\n\nTwo.\n\nEXT. C - NIGHT\n\nThree.\n"

    def numbers(play):
        rows = [row for p in play.pages for row in p.lines if row]
        return [[(p.at, p.spans[0][0]) for p in r if p.kind == "scene_number"] for r in rows]

    assert [n for n in numbers(screenplay(script)) if n] == [[(-6, "7"), (WIDTH + 2, "7")]]
    left, right = NUMBER_AT
    numbered = [n for n in numbers(screenplay(script, numbered=True)) if n]
    assert numbered == [[(left, x), (right, x)] for x in ("1", "7", "8")]


def test_dual_dialogue_side_by_side():
    page = screenplay("BRICK ^\nScrew it.\n\nSTEEL ^\nScrew it all.\n").pages[0]
    assert len(page.lines) == 2
    left, right = page.lines[0]
    assert (left.kind, right.kind, left.at < right.at) == ("character", "character", True)
    assert [p.kind for p in page.lines[1]] == ["dialogue", "dialogue"]


def test_sections_synopses_and_notes_not_printed():
    pages = screenplay("# Act one\n\n= They meet.\n\nA room. [[a note]]\n\n/* cut */\n").pages
    assert [text(r) for r in pages[0].lines] == ["        A room."]


def test_page_break_forced():
    pages = screenplay("One.\n\n===\n\nTwo.\n").pages
    assert [[text(r).strip() for r in p.lines] for p in pages] == [["One."], ["Two."]]
    assert [p.number for p in pages] == [1, 2]


def test_pages_full_and_never_start_blank():
    pages = screenplay("\n\n".join(f"Action {i}." for i in range(100))).pages
    assert [len(p.lines) for p in pages] == [LINES, LINES, LINES, 31]
    assert all(p.lines[0] for p in pages)


def test_scene_heading_never_last_on_a_page():
    filler = "\n\n".join(f"Action {i}." for i in range(27))  # 53 lines
    pages = screenplay(f"{filler}\n\nINT. HOUSE - DAY\n\nLong action.\n").pages
    assert kinds(pages[0])[-1] == "action"
    assert kinds(pages[1])[:3] == ["scene_heading", "", "action"]


def test_a_heading_kept_with_a_speech_split_after_a_parenthetical():
    # The speech's third line is a parenthetical, so it can only split after the fourth.
    filler = "!" + "\n".join(["Line."] * 48)
    speech = "BOB\nOne.\n(beat)\nTwo.\nThree.\nFour.\n"
    pages = screenplay(f"{filler}\n\nINT. HOUSE - DAY\n\n{speech}").pages
    assert kinds(pages[0])[-1] == "action"
    assert kinds(pages[1])[:3] == ["scene_heading", "", "character"]
    # A line more of room and the heading stays, the speech split after its fourth line.
    pages = screenplay(f"{filler[:-6]}\n\nINT. HOUSE - DAY\n\n{speech}").pages
    assert kinds(pages[0])[-7:] == [
        *["scene_heading", "", "character", "dialogue", "parenthetical", "dialogue", "more"]
    ]


def test_two_headings_in_a_row_kept_together():
    filler = "!" + "\n".join(["Line."] * 50)
    pages = screenplay(f"{filler}\n\nINT. HOUSE - DAY\n\nEXT. YARD - DAY\n\nQuiet.\n").pages
    assert kinds(pages[0])[-1] == "action"
    assert kinds(pages[1])[:5] == ["scene_heading", "", "scene_heading", "", "action"]


def test_a_tab_counts_as_four_spaces():
    pages = screenplay("BOB\nOne\ttwo.\n").pages
    assert text(pages[0].lines[1]) == " " * 18 + "One    two."


def test_live_previews_places_are_the_pages():
    """Live Preview lays a script out in CSS, as many characters in and as wide as these."""
    root = Path(__file__).resolve().parents[2]
    css = (root / "src/lib/editors/text/fountain-live.ts").read_text()
    padding = dict(re.findall(r"cm-fl-([a-z]+)': \{ paddingInline(?:Start)?: '([^']+)'", css))
    for kind, (at, width) in PLACES.items():
        if kind in padding:
            end = WIDTH - at - width
            assert padding[kind] in (f"{at}ch {end}ch", f"{at}ch"), kind
    assert set(padding) == {"character", "parenthetical", "dialogue", "lyrics"}
    assert f"maxInlineSize: 'calc({WIDTH}ch" in css


def test_dialogue_split_with_more_and_contd():
    filler = "\n\n".join(f"Action {i}." for i in range(25))  # 49 lines
    speech = "\n".join(f"Line {i}." for i in range(8))
    pages = screenplay(f"{filler}\n\nBRICK (V.O.)\n{speech}\n").pages
    first = [text(r).strip() for r in pages[0].lines]
    assert first[-6:] == ["", "BRICK (V.O.)", "Line 0.", "Line 1.", "Line 2.", "(MORE)"]
    assert len(pages[0].lines) == LINES
    second = [text(r).strip() for r in pages[1].lines]
    assert second[:2] == ["BRICK (V.O.) (CONT'D)", "Line 3."]
    assert second[-1] == "Line 7."


def test_short_speech_moved_whole_and_parenthetical_kept_with_its_line():
    filler = "\n\n".join(f"Action {i}." for i in range(25))  # 49 lines
    pages = screenplay(f"{filler}\n\nBRICK\nOne.\nTwo.\n(beat)\nThree.\nFour.\n").pages
    # Room for the name, One., Two. and (MORE), but not the parenthetical without Three.
    assert [text(r).strip() for r in pages[0].lines][-4:] == ["BRICK", "One.", "Two.", "(MORE)"]
    assert [text(r).strip() for r in pages[1].lines][:2] == ["BRICK (CONT'D)", "(beat)"]
    filler = "\n\n".join(f"Action {i}." for i in range(27))  # 53 lines
    pages = screenplay(f"{filler}\n\nBRICK\nOne.\nTwo.\nThree.\n").pages
    assert [text(r).strip() for r in pages[1].lines][0] == "BRICK"


def test_action_split_keeping_two_lines_each_side():
    filler = "\n\n".join(f"Action {i}." for i in range(26))  # 51 lines
    action = "\n".join(f"Beat {i}." for i in range(6))
    pages = screenplay(f"{filler}\n\n{action}\n").pages
    assert [text(r).strip() for r in pages[0].lines][-4:] == ["", "Beat 0.", "Beat 1.", "Beat 2."]
    assert [text(r).strip() for r in pages[1].lines][0] == "Beat 3."
    pages = screenplay(f"{filler}\n\nOne.\nTwo.\nThree.\nFour.\n").pages
    assert [text(r).strip() for r in pages[1].lines] == ["Three.", "Four."]
    filler = "\n\n".join(f"Action {i}." for i in range(27))  # 53 lines, room for one
    pages = screenplay(f"{filler}\n\nOne.\nTwo.\nThree.\n").pages
    assert [text(r).strip() for r in pages[1].lines] == ["One.", "Two.", "Three."]


def test_title_page():
    title = screenplay(
        "Title: **BRICK**\nCredit: by\nAuthor: Stu\nDraft date: 2012\n"
        "Contact:\n    Next Level\n    1588 Mission\n\nA room.\n"
    ).title
    assert title is not None
    assert title.centre == [[("BRICK", "b")], [], [("by", "")], [], [("Stu", "")]]
    assert title.left == [[("Next Level", "")], [("1588 Mission", "")]]
    assert title.right == [[("2012", "")]]
    assert screenplay("A room.\n").title is None


def test_a_long_script_pages_quickly():
    scene = (
        "INT. HOUSE - DAY\n\nBrick walks in and looks around the room for a long while, as if "
        "something were missing from it.\n\nBRICK\nWhere is everyone?\n(beat)\nHello?\n\n"
        "STEEL (O.S.)\nIn here! And bring the beer, it's been a long day for all of us.\n\n"
    )
    source = scene * 600
    start = time.perf_counter()
    pages = screenplay(source).pages
    took = time.perf_counter() - start
    assert len(pages) > 120
    assert all(len(p.lines) <= LINES and p.lines[0] for p in pages)
    assert all(kinds(p)[-1] not in ("scene_heading", "character") for p in pages)
    assert took < 2, took


def test_api(tmp_path):
    client = TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))
    body = client.post("/api/documents/screenplay", json={"text": "Title: X\n\nA room.\n"})
    assert body.status_code == 200
    data = body.json()
    assert data["count"] == 1
    assert data["title"]["centre"] == [[["X", ""]]]
    assert data["pages"][0]["lines"] == [
        [{"at": 0, "kind": "action", "spans": [["A room.", ""]], "source": 2}]
    ]
    asked = {"text": "INT. ROOM - DAY\n\nA room.\n", "numbered": True}
    first = client.post("/api/documents/screenplay", json=asked).json()["pages"][0]["lines"][0]
    assert [(p["kind"], p["spans"]) for p in first] == [
        ("scene_number", [["1", ""]]),
        ("scene_heading", [["INT. ROOM - DAY", ""]]),
        ("scene_number", [["1", ""]]),
    ]

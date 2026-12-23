"""Screenplays in Fountain parsed (docs/editors/text-editor/fountain.md): the cases the editor
reads too, each line's kind and a line's emphasis, then the elements as the spec's examples
have them: the title page, scene numbers, characters' extensions, dual dialogue, forced marks,
and notes and the boneyard left out."""

import json
from pathlib import Path

import pytest

from jig.documents.fountain import parse, scene_numbers, spans

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "src/lib/editors/text/fountain-cases.json").read_text())


@pytest.mark.parametrize("case", CASES["lines"], ids=lambda c: c["name"])
def test_each_line_is_read_as_the_editor_reads_it(case):
    assert parse("\n".join(case["text"])).kinds == case["kinds"]


@pytest.mark.parametrize("case", CASES["emphasis"], ids=lambda c: c["name"])
def test_emphasis_is_read_as_the_editor_reads_it(case):
    assert [list(s) for s in spans(case["text"])] == case["spans"]


@pytest.mark.parametrize("case", CASES["numbers"], ids=lambda c: c["name"])
def test_scenes_are_numbered_as_the_editor_numbers_them(case):
    assert scene_numbers(case["written"]) == case["numbers"]


def text(lines):
    return ["".join(run for run, _ in line) for line in lines]


SCRIPT = """Title:
    _**BRICK & STEEL**_
    _**FULL RETIRED**_
Credit: Written by
Author: Stu Maschwitz
Draft date: 1/20/2012
Contact:
    Next Level Productions
    1588 Mission Dr.

EXT. BRICK'S PATIO - DAY #1#

A gorgeous day.  The sun is shining.  But BRICK BRADDOCK, retired police detective, is sitting
quietly, contemplating -- something.
\tHe looks up. [[Is this too much?]]

BRICK (V.O.)
(quietly)
Screw retirement.

STEEL ^
Screw retirement.

.SNIPER SCOPE POV #12A#

/* Cut, for now.

INT. GONE - NIGHT

*/
!CUT TO:

# Act Two

= Brick and Steel come out of retirement.

>THE END<
"""


def test_the_title_page_is_read_by_its_keys():
    script = parse(SCRIPT)
    assert [e.key for e in script.title] == ["Title", "Credit", "Author", "Draft date", "Contact"]
    title = script.title_value("TITLE")
    assert title is not None
    assert title[0] == [("BRICK & STEEL", "bu")] and len(title) == 2
    contact = script.title_value("contact")
    assert contact is not None
    assert text(contact) == ["Next Level Productions", "1588 Mission Dr."]
    assert script.title_value("Copyright") is None
    # Only at the top: further down, a key is action.
    assert not parse("Hello.\n\nTitle: Late").title


def test_the_elements_are_read_with_their_marks_taken_out():
    els = parse(SCRIPT).elements
    assert [e.kind for e in els] == [
        "scene_heading",
        "action",
        "character",
        "parenthetical",
        "dialogue",
        "character",
        "dialogue",
        "scene_heading",
        "action",
        "section",
        "synopsis",
        "centred",
    ]
    heading, action, brick, _, _, steel, _, scope, cut, section, _, end = els
    assert text(heading.lines) == ["EXT. BRICK'S PATIO - DAY"] and heading.number == "1"
    assert not heading.forced and scope.forced and scope.number == "12A"
    assert text(scope.lines) == ["SNIPER SCOPE POV"]
    # Action keeps its lines and leading spaces, a tab as four, its note left out.
    assert text(action.lines)[2] == "    He looks up."
    assert (action.first, action.last) == (12, 14)
    assert text(brick.lines) == ["BRICK"] and brick.extension == "(V.O.)"
    assert (brick.dual, steel.dual) == ("left", "right") and text(steel.lines) == ["STEEL"]
    # The boneyard is gone, and `!` makes action of what would be a transition.
    assert cut.forced and text(cut.lines) == ["CUT TO:"]
    assert section.depth == 1 and text(end.lines) == ["THE END"]


def test_windows_line_breaks_keep_the_lines():
    script = parse("INT. HOUSE - DAY\r\n\r\nBOB\r\nHi.\r\n")
    assert script.kinds == ["scene_heading", "blank", "character", "dialogue", "blank"]


def test_emphasis_nests_only_so_deep():
    # A mark already open is text, so marks nested thousands deep never go past three.
    line = "*_**" * 2000 + "x" + "**_*" * 2000
    runs = spans(line)
    assert "".join(run for run, _ in runs).count("x") == 1
    assert {style for _, style in runs} <= {"", "i", "u", "b", "iu", "bi", "bu", "biu"}

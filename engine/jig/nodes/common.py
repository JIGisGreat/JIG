"""What more than one pack uses, so packs never import each other."""

import json
import re
import time
from collections.abc import Callable, Iterable
from datetime import date, datetime
from typing import Any

from .. import files
from ..messages import Message
from ..node import Input
from ..operations.errors import Invalid
from ..runtimes import licences


def made_by(found: Any, kind: str) -> list[dict[str, str]]:
    """What a node that gives automations or tasks (`found`, each with an `id`) says of what the
    chat or run that last wrote each had read from outside, since its words may be what a
    planted page said (`Node.outside`'s `made` check; `kind` is `automation` or `task`)."""
    ids = [str(x["id"]) for x in found if isinstance(x, dict) and x.get("id")]
    return [{"check": "made", "keys": ",".join(f"{kind}:{i}" for i in ids)}] if ids else []


# ── JIG's own models (the image nodes', Transcribe Audio's) ─────────────────

MODEL_FILE = "The file's name in {folder}/ in JIG's models folder, from Preferences › AI › Models"


async def model_files(ops: Any, kind: str) -> list[dict[str, Any]]:
    """The files in a kind's folder of JIG's models (`speech_models/`), for a loader's File, each
    with its licence and what it restricts in words, or that it isn't known
    (docs/architecture/safeguards/generated-media.md#licences)."""
    return [
        {
            "value": f["name"].removeprefix(kind + "/"),
            "label": f["name"].removeprefix(kind + "/"),
            "detail": licences.in_words(ops.model_terms(f["name"])),
        }
        for f in ops.pytorch.files.listed()
        if f["folder"] == kind
    ]


# ── Saving a file (Save Text, Save JSON, Export Database) ────────────────────

# Where a relative path starts: `{files}` is filled with the files folder's path
# (docs/graph/nodes/input-widgets.md#paths).
RELATIVE = "Relative paths start in {files}"
FOLDER = f"A folder. {RELATIVE}; empty is the files folder itself"
FILE = (
    "The file's name, inside Folder. A path here is inside Folder too (Folder notes and File "
    "notes/a.txt is notes/notes/a.txt), so give the path here with Folder empty, or the name alone"
)

# The inputs If Exists uses only for its Number value, hidden for the rest.
NUMBER = ("if_exists", "number")
PADDING = "Number: how many digits the number has (3 numbers notes.txt as notes.001.txt)"
DELIMITER = "Number: what goes before the number: . _ - or a space"

# What a node that writes a whole new file does when it's there (Download File, Save Media,
# Export Database, Compress, Encrypt, Decrypt); Save Text adds Append and Prepend.
IF_EXISTS = [("overwrite", "Overwrite"), ("number", "Number"), ("error", "Error")]
WHEN_THERE = (
    "If the file is there: overwrite it, save under the next numbered name, or stop with an error"
)


# A save that takes a list numbers each of its files (Save Image's), so these are always used.
LISTED = "for Number and for each of a list's files"


def if_exists_inputs(default: str = "overwrite", lists: bool = False) -> tuple[Input, Input, Input]:
    """If Exists, with the Delimiter and Padding its Number value uses; with `lists`, a list's
    files use them too, so they're never hidden."""
    delimiter = f"What goes before the number, {LISTED}: . _ - or a space" if lists else DELIMITER
    padding = f"How many digits the number has, {LISTED} (3: shot.001)" if lists else PADDING
    used = None if lists else NUMBER
    return (
        Input("enum", options=IF_EXISTS, default=default, description=WHEN_THERE),
        Input(str, default=".", description=delimiter, usage_by_menu=used),
        Input(int, default=3, min=1, soft_max=6, description=padding, usage_by_menu=used),
    )


# ── Timeouts (Git's, FFmpeg's, Run Command's, the web nodes') ────────────────

WAITS = "0 waits as long as it takes"


def timeout(
    program: str,
    default: float,
    soft_max: float = 3600.0,
    step: float = 10.0,
    description: str = "",
    panel: str | None = None,
) -> Input:
    """Seconds before `program` (Git, FFmpeg, it) is stopped; a description in place of that
    says what else the seconds are, as the web nodes' wait for the server. `panel` folds it in
    the node's panel of that id (docs/graph/nodes/menus-and-panels.md#panels)."""
    return Input(
        float,
        default=default,
        min=0.0,
        soft_max=soft_max,
        step=step,
        description=description or f"Seconds before {program} is stopped. {WAITS}",
        panel=panel,
    )


def join(ctx: Any, folder: str, file: str) -> str:
    return str(files.join(ctx.path(""), folder, file))


def saved(path: Any) -> dict:
    """The file a save wrote, as the save nodes output it."""
    return {"path": str(path), "folder": str(path.parent), "file_name": path.name}


# ── Progress (Git's, FFmpeg's, Download File's) ─────────────────────────────


def progress(node: Any) -> Callable[[float | None, str | Message], None]:
    """A program's progress on the node, ten times a second at most."""
    shown = [0.0]

    def show(fraction: float | None, phase: str | Message) -> None:
        now = time.monotonic()
        if now - shown[0] >= 0.1 or fraction == 1.0:
            shown[0] = now
            node.ctx.progress(fraction, phase)

    return show


# ── Dates (Date and Time, Wait For) ──────────────────────────────────────────

type When = date | datetime


def now() -> datetime:
    """Now, in the engine's time zone, to the second."""
    return datetime.now().astimezone().replace(microsecond=0)


def read_date(text: str) -> When:
    """A date as text read: a date alone as a date, a date and time as a datetime (aware when it
    has an offset), and empty as now."""
    text = text.strip()
    if not text:
        return now()
    try:
        if "T" not in text and " " not in text:
            return date.fromisoformat(text)
        return datetime.fromisoformat(text)
    except ValueError:
        raise Invalid(
            "{text} isn't a date: write one as 2026-10-19 or 2026-10-19T09:30", text=repr(text)
        ) from None


def instant(when: When) -> datetime:
    """A date as an aware time: one without an offset in the engine's time zone, and a date alone
    at its midnight."""
    if not isinstance(when, datetime):
        when = datetime(when.year, when.month, when.day)
    return when if when.tzinfo else when.astimezone()


# ── Vectors ───────────────────────────────────────────────────────────────────

# A Dimensions property's options: the vector type its sockets take.
DIMENSIONS = [("vector2", "2D"), ("vector3", "3D"), ("vector4", "4D")]


# ── Update nodes' fields (docs/graph/nodes/item-lists.md#field-lists) ───────────────────

FIELDS = (
    "The fields to change, a socket each, picked from those it has; a socket wins over the same "
    "field in Changes, and one left empty clears its field"
)


# A library item's fields that an empty socket removes, as null does in Changes.
LIBRARY_NULLABLE = ("catalogue", "tags", "author", "licence", "copyright")


def changes_with(
    changes: Any, fields: dict[str, Any], nullable: Iterable[str] = ()
) -> dict[str, Any]:
    """Changes with the fields picked as sockets over it. An empty text field in `nullable` is
    null, which clears what an empty text can't (a parent, a catalogue); the rest are given as
    they are, so an empty text field is empty text. Changes written as JSON text is read as
    an object, and text that doesn't parse (a brace too many) says where, so a model can mend
    it rather than guess."""
    if isinstance(changes, str) and changes.strip()[:1] == "{":
        try:
            changes = json.loads(changes)
        except json.JSONDecodeError as e:
            raise Invalid(
                "Changes isn't valid JSON: {problem} at character {at}",
                problem=e.msg,
                at=e.pos + 1,
            ) from None
    if not isinstance(changes, dict):
        raise Invalid("Changes must be an object of fields")
    out = dict(changes)
    for k, v in fields.items():
        out[k] = None if k in nullable and (v is None or str(v).strip() == "") else v
    return out


def tag_list(tags: Any) -> Any:
    """Tags typed in a field, separated by commas, as a list; a list as it is."""
    return [t.strip() for t in tags.split(",") if t.strip()] if isinstance(tags, str) else tags


def project_field(what: str) -> Input:
    """The project something that starts runs runs them in
    (docs/library/projects.md#runs-carry-their-project)."""
    return Input(
        str,
        id="project",
        default="",
        suggest="projects",
        description=f"The key of the project {what} in (project:<id>), from List Projects; "
        "empty for none",
    )


def name_field(what: str) -> Input:
    return Input(str, id="name", default="", description=f"The {what}'s name")


def description_field(what: str) -> Input:
    return Input(
        str, id="description", multiline=True, default="", description=f"What the {what} is for"
    )


def catalogue_field() -> Input:
    return Input(
        str,
        id="catalogue",
        default="",
        suggest="catalogues",
        description="A catalogue's id, from List Catalogues; empty for none",
    )


def icon_field() -> Input:
    return Input(
        str,
        id="icon",
        default="",
        description="An Iconify icon's name (lucide:star); empty for none",
    )


def icon_colour_field() -> Input:
    return Input(
        str,
        id="icon_colour",
        name="Icon Colour",
        default="",
        description="Its icon's colour: primary, accent or #rrggbb; empty for the text's",
    )


def asset_fields() -> list[Input]:
    """A library item's tags, author, licence and copyright, as its front matter has them."""
    return [
        Input(str, id="tags", default="", description="Separated by commas; empty for none"),
        Input(str, id="author", default="", description="Who made it; empty for no one"),
        Input(
            str, id="licence", default="", description="Its licence, such as MIT; empty for none"
        ),
        Input(str, id="copyright", default="", description="Its copyright notice; empty for none"),
    ]


# ── Agents (named by the agents, chats and tasks nodes) ──────────────────────

AGENT = "An agent's key (agent:<id>), from List Agents"


# ── Pictures (chats', agents' and dashboards') ───────────────────────────────

# What a picture is set from: a file, or an image reference, such as a resource's.
PICTURE = (
    "A picture file (PNG, JPEG, GIF or WebP), or an image (image:<id>), such as one from List "
    f"Resources; empty removes it. {RELATIVE}"
)
# A background picture's settings, as an area's (docs/editors/window/backgrounds.md).
DIM = "How far the picture fades into the editor's colour, so what's over it reads"
BLUR = "How much the picture is blurred"


# ── Models' answers (Ollama Chat, Agent) ─────────────────────────────────────

# Some models ignore "think: false" and write their thinking into the answer.
_THINK_TAGS = re.compile(r"^\s*<think>(.*?)(?:</think>\s*|$)", re.DOTALL)


def split_thinking(content: str, thinking: str) -> tuple[str, str]:
    """A model's answer and its thinking, with any thinking written at the answer's start in
    `<think>` tags moved to the thinking."""
    if m := _THINK_TAGS.match(content):
        return content[m.end() :], (thinking + "\n" + m.group(1)).strip()
    return content, thinking

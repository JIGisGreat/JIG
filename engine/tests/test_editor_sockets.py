"""What an area widget takes and gives (docs/editors/dashboard/apps.md): the
engine's descriptors are the editor's, by id and socket type (F21b)."""

import re
from pathlib import Path

from jig.editor_sockets import EDITOR_SOCKETS, has_action, socket_type
from jig.registry.base import BUILTIN_TYPES

ROOT = Path(__file__).resolve().parents[2]


def editor_descriptors() -> dict[str, dict[str, object]]:
    """`EDITOR_SOCKETS` in src/lib/app/editor-sockets.ts, read from its source: each editor
    type's inputs and outputs (id to type) and actions."""
    text = (ROOT / "src/lib/app/editor-sockets.ts").read_text()
    table = text.split("export const EDITOR_SOCKETS", 1)[1]
    found: dict[str, dict[str, object]] = {}
    # Each type starts a line of its own, at one tab, and holds its three lists.
    for m in re.finditer(r"^\t([a-z0-9]+): \{\n(.*?)^\t\}", table, re.S | re.M):
        body = m.group(2)
        sides = re.split(r"^\t\t(inputs|outputs|actions): ", body, flags=re.M)[1:]
        d: dict[str, object] = {}
        for side, part in zip(sides[::2], sides[1::2], strict=True):
            if side == "actions":
                d[side] = tuple(re.findall(r"\{ id: '([a-z_]+)' \}", part))
            else:
                d[side] = dict(re.findall(r"id: '([a-z_]+)', type: '([a-z_0-9]+)'", part))
        found[m.group(1)] = d
    return found


def test_the_engine_knows_what_each_editor_takes_and_gives():
    editors = editor_descriptors()
    assert set(editors) == set(EDITOR_SOCKETS) and editors
    for editor, d in EDITOR_SOCKETS.items():
        assert editors[editor] == {"inputs": d.inputs, "outputs": d.outputs, "actions": d.actions}


def test_each_socket_is_a_socket_type_and_named_in_the_editor_plan():
    known = {t.id for t in BUILTIN_TYPES}
    plan = (ROOT / "src/lib/app/editors.ts").read_text()
    for editor, d in EDITOR_SOCKETS.items():
        assert set(d.inputs.values()) | set(d.outputs.values()) <= known
        entry = plan.split(f"\t{editor}: {{\n\t\ttype: '{editor}',", 1)[1].split("\n\t},", 1)[0]
        names = re.search(r"sockets: \(\) => \(\{(.*)\}\),", entry)
        assert names, editor
        named = set(re.findall(r"([a-z_]+): t\(", names.group(1)))
        assert named == set(d.inputs) | set(d.outputs) | set(d.actions), editor


def test_a_socket_is_looked_up_by_editor_side_and_id():
    assert socket_type("files", "outputs", "file") == "string"
    assert socket_type("files", "inputs", "file") is None
    assert socket_type("info", "inputs", "anything") is None
    assert has_action("chat", "send") and not has_action("tasks", "send")


def test_editors_that_show_content_take_it():
    assert socket_type("image", "inputs", "image") == "image"
    assert socket_type("video", "inputs", "media") == "media"
    assert socket_type("view3d", "inputs", "geometry") == "geometry"
    assert socket_type("text", "inputs", "text") == "string"
    assert socket_type("files", "inputs", "show_file") == "string"

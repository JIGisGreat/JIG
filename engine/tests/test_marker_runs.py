"""Markers that run workflows (docs/editors/timeline.md#markers-that-run-workflows): a marker's
run set through JIG, signed with this engine's key and so allowed; one from elsewhere, or one
changed since, refused until it's set again; and playback passing one starting its workflow with
the marker's event."""

import asyncio
import json
import os

import opentimelineio as otio
import pytest
from test_files import SETTINGS

from jig.environment import Environment
from jig.log import EngineLog
from jig.operations import Operations
from jig.operations.errors import Invalid
from jig.paths import Paths

RUN = {
    "workflow": "lib:greet:root",
    "inputs": {"who": {"kind": "event", "field": "name"}, "n": {"kind": "static", "value": 3}},
}


def go(coro):
    return asyncio.run(coro)


@pytest.fixture(name="marker_ops")
def operations(tmp_path):
    paths = Paths.under(tmp_path)
    paths.prepare()
    paths.files.mkdir(parents=True, exist_ok=True)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home")}
    return Operations(paths, Environment(paths.settings, env), EngineLog(), lambda: SETTINGS)


@pytest.fixture(name="marked")
def marked_sequence(marker_ops):
    """A sequence at 25 fps with a marker at frame 50, its path and the marker's id."""
    path = marker_ops.new_sequence("", "cut", frame_rate=25)["path"]
    mid = go(marker_ops.add_marker(path, "Drop", 50, "red"))["marker"]
    return path, mid


def test_a_run_set_here_is_kept_in_the_file_and_allowed(marker_ops, marked):
    path, mid = marked
    info = go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    m = info["markers"][0]
    assert (m["run"], m["allowed"]) == (RUN, True)
    timeline = otio.adapters.read_from_file(path)
    marker = otio.core.serialize_json_to_string(timeline.tracks.markers[0])
    own = json.loads(marker)["metadata"]["jig"]
    assert own["run"] == RUN and len(own["allowed"]) == 64
    # The key is the engine's alone.
    assert marker_ops.paths.marker_key.stat().st_mode & 0o777 == 0o600
    # Moving or renaming it keeps it allowed; null runs nothing.
    info = go(marker_ops.change_markers(path, [mid], move=5, changes={"name": "Lift"}))
    assert info["markers"][0]["allowed"] is True
    info = go(marker_ops.change_markers(path, [mid], changes={"run": None}))
    assert "run" not in info["markers"][0] and "allowed" not in info["markers"][0]


def test_a_run_is_checked(marker_ops, marked):
    path, mid = marked
    with pytest.raises(Invalid, match="can't change"):
        go(marker_ops.change_markers(path, [mid], changes={"run": {"workflow": "x", "on": 1}}))
    bad = {"workflow": "x", "inputs": {"a": {"kind": "control", "component": "c"}}}
    with pytest.raises(Invalid, match="static or event"):
        go(marker_ops.change_markers(path, [mid], changes={"run": bad}))


def test_a_run_from_elsewhere_or_changed_since_isnt_allowed(marker_ops, marked):
    path, mid = marked
    go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    with open(path) as f:
        text = f.read()
    # Changed in the file by hand: what it runs is no longer what JIG signed.
    changed = text.replace("lib:greet:root", "lib:other:root")
    with open(path, "w") as f:
        f.write(changed)
    m = marker_ops.sequence_info(path)["markers"][0]
    assert (m["run"]["workflow"], m["allowed"]) == ("lib:other:root", False)
    with pytest.raises(Invalid, match="wasn't set in this JIG"):
        marker_ops.run_marker(path, mid)
    # Another engine's key signs it differently.
    with open(path, "w") as f:
        f.write(text)
    marker_ops.paths.marker_key.write_bytes(b"k" * 32)
    assert marker_ops.sequence_info(path)["markers"][0]["allowed"] is False
    # Set again here (the Timeline's Allow), it runs.
    info = go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    assert info["markers"][0]["allowed"] is True


def test_a_run_a_node_sets_or_copied_to_another_marker_waits_for_allow(marker_ops, marked):
    path, mid = marked
    cause = {"kind": "run", "run": "r1", "workflow": {"id": "w", "name": "W"}, "node": "n"}
    info = go(marker_ops.change_markers(path, [mid], changes={"run": RUN}, cause=cause))
    assert (info["markers"][0]["run"], info["markers"][0]["allowed"]) == (RUN, False)
    with pytest.raises(Invalid, match="wasn't set in this JIG"):
        marker_ops.run_marker(path, mid)
    # A signed run copied onto another marker isn't that marker's.
    go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    other = go(marker_ops.add_marker(path, "Lift", 80, "blue"))["marker"]
    timeline = otio.adapters.read_from_file(path)
    first, second = timeline.tracks.markers
    second.metadata["jig"] = {**dict(second.metadata["jig"]), **dict(first.metadata["jig"])}
    second.metadata["jig"]["id"] = other
    otio.adapters.write_to_file(timeline, path)
    found = {m["id"]: m for m in marker_ops.sequence_info(path)["markers"]}
    assert found[mid]["allowed"] is True and found[other]["allowed"] is False


def test_passing_a_marker_starts_its_workflow_with_its_event(marker_ops, marked, monkeypatch):
    path, mid = marked
    with pytest.raises(Invalid, match="runs nothing"):
        marker_ops.run_marker(path, mid)
    go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    asked = {}

    class Started:
        id = "r1"

    def start_target(target, bindings, event, source, klass, place=None):
        asked.update(target=target, bindings=bindings, event=event, source=source, klass=klass)
        return Started(), None

    monkeypatch.setattr(marker_ops, "start_target", start_target)
    assert marker_ops.run_marker(path, mid) == "r1"
    assert asked["target"] == "lib:greet:root"
    assert asked["event"] == {
        "name": "Drop",
        "frame": 50,
        "time": 2.0,
        "sequence": path,
        "marker": mid,
    }
    assert {k: b.model_dump() for k, b in asked["bindings"].items()} == RUN["inputs"]
    assert asked["source"]["kind"] == "sequence" and asked["source"]["title"] == "Drop"
    assert asked["klass"] == "interactive"
    assert json.loads(json.dumps(asked["source"]))["marker"] == mid


def test_the_signature_covers_the_events_fields_and_the_sequences_path(marker_ops, marked):
    """Q-15: what a run is given is what's signed. A node renaming or moving a marker, or the
    file copied elsewhere, waits for Allow; the user's own change keeps it allowed."""
    path, mid = marked
    go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    cause = {"kind": "run", "run": "r1", "workflow": {"id": "w", "name": "W"}, "node": "n"}
    info = go(marker_ops.change_markers(path, [mid], changes={"name": "Lift"}, cause=cause))
    assert info["markers"][0]["allowed"] is False
    go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    info = go(marker_ops.change_markers(path, [mid], move=5, cause=cause))
    assert info["markers"][0]["allowed"] is False
    # The user's changes, the frame rate's too, keep it allowed.
    go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    info = go(marker_ops.change_markers(path, [mid], move=3, changes={"name": "Drop"}))
    assert info["markers"][0]["allowed"] is True
    info = go(marker_ops.change_sequence(path, {"frame_rate": 30}))
    assert info["markers"][0]["allowed"] is True
    # The same file under another name, as copied there, isn't the one signed.
    copy = os.path.join(os.path.dirname(path), "copy.otio")
    with open(path) as f, open(copy, "w") as out:
        out.write(f.read())
    assert marker_ops.sequence_info(copy)["markers"][0]["allowed"] is False
    with pytest.raises(Invalid, match="wasn't set in this JIG"):
        marker_ops.run_marker(copy, mid)


def test_a_path_with_dots_is_the_same_file_for_signing_and_checking(marker_ops, marked):
    # H167 review: the path was signed as given, so `a/../cut.otio` was another sequence.
    path, mid = marked
    go(marker_ops.change_markers(path, [mid], changes={"run": RUN}))
    here = os.path.dirname(path)
    os.makedirs(os.path.join(here, "a"), exist_ok=True)
    roundabout = os.path.join(here, "a", "..", os.path.basename(path))
    assert marker_ops.sequence_info(roundabout)["markers"][0]["allowed"] is True
    info = go(marker_ops.change_markers(roundabout, [mid], changes={"name": "Lift"}))
    assert info["markers"][0]["allowed"] is True
    assert marker_ops.sequence_info(path)["markers"][0]["allowed"] is True

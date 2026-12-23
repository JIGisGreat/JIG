"""Files and folders watched for changes made outside JIG (docs/architecture/file-watching.md)."""

import json
import time
from pathlib import Path

import pytest
from helpers import group, state, workflow
from test_operations import client

from jig.files import notifier, watching
from jig.files.watching import Heard, Place, Watching

WAIT = 10.0


def until(found, seconds: float = WAIT):
    """`found()` once it's truthy, waiting for the watcher's thread and the event loop."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if got := found():
            return got
        time.sleep(0.05)
    raise AssertionError("not heard in time")


def shown(ops) -> list:
    """The places windows show (JIG's own folders are always watched)."""
    found = ops.watching.places.items()
    return [p for owner, places in found if owner.startswith("shown:") for p in places]


def outside(seen: list, path: Path) -> list:
    return [
        e
        for e in seen
        if e.get("what") == "files" and e["by"]["kind"] == "outside" and str(path) in e["paths"]
    ]


@pytest.fixture(name="watched")
def watched_app(tmp_path):
    """A running app, its folder `here` shown by a window, and the changes announced."""
    here = tmp_path / "here"
    here.mkdir()
    with client(tmp_path) as c:
        ops = state(c).ops
        seen: list = []
        ops.listeners.add(seen.append)
        with c.websocket_connect("/api/events") as ws:
            assert ws.receive_json()["type"] == "hello"
            ws.send_json({"type": "watch", "paths": [str(here)]})
            until(lambda: str(here) in ops.watching.opened())
            yield c, ops, here, seen


def test_a_change_outside_jig_in_a_shown_folder_is_announced(watched):
    _c, _ops, here, seen = watched
    (here / "new.txt").write_text("from another program")
    event = until(lambda: outside(seen, here / "new.txt"))[0]
    assert event["by"]["text"] == "outside JIG"
    assert str(here) in event["paths"]


def test_jigs_own_change_is_announced_once(watched):
    c, _ops, here, seen = watched
    saved = c.put("/api/files/text", json={"path": str(here / "mine.txt"), "text": "hi"})
    assert saved.status_code == 200
    (here / "later.txt").write_text("after")
    until(lambda: outside(seen, here / "later.txt"))
    assert not outside(seen, here / "mine.txt")
    assert [e for e in seen if e.get("what") == "files" and e["by"]["kind"] == "user"]


def test_a_windows_places_go_with_its_socket(tmp_path):
    here = tmp_path / "here"
    here.mkdir()
    with client(tmp_path) as c:
        ops = state(c).ops
        with c.websocket_connect("/api/events") as ws:
            ws.receive_json()
            ws.send_json({"type": "watch", "paths": [str(here), 7, "", str(here / "a.txt")]})
            places = until(lambda: shown(ops))
            assert [p.path for p in places] == [here, here / "a.txt"]
            ws.send_json({"type": "watch", "paths": []})
            until(lambda: not shown(ops))
            ws.send_json({"type": "watch", "paths": [str(here)]})
            until(lambda: shown(ops))
            ws.send_text("not json")
        until(lambda: not shown(ops))


def test_what_a_place_wants(tmp_path):
    w = Watching()
    (tmp_path / "flat" / "sub").mkdir(parents=True)
    (tmp_path / "deep" / "a" / "b" / "c").mkdir(parents=True)
    (tmp_path / "one" / "a" / "b").mkdir(parents=True)
    (tmp_path / "file.txt").write_text("x")
    w.set("shown:1", [Place(tmp_path / "flat"), Place(tmp_path / "file.txt")])
    w.set("trigger:t", [Place(tmp_path / "deep", -1), Place(tmp_path / "one", 1)])
    assert w.wanted(tmp_path / "flat" / "x.txt")
    assert w.wanted(tmp_path / "flat")
    assert not w.wanted(tmp_path / "flat" / "sub" / "x.txt")
    assert w.wanted(tmp_path / "file.txt")
    assert not w.wanted(tmp_path / "other.txt")
    assert w.wanted(tmp_path / "deep" / "a" / "b" / "c" / "x.txt")
    assert w.wanted(tmp_path / "one" / "a" / "x.txt")
    assert not w.wanted(tmp_path / "one" / "a" / "b" / "x.txt")
    assert w.owners(tmp_path / "file.txt") == ["shown:1"]
    assert w.owners(tmp_path / "deep" / "a" / "x") == ["trigger:t"]
    w.drop("shown:1")
    assert not w.wanted(tmp_path / "flat" / "x.txt")


def test_jigs_own_paths_are_kept_for_a_moment(tmp_path, monkeypatch):
    w = Watching()
    w.set("shown:1", [Place(tmp_path)])
    got: list = []
    w.heard = got.extend
    w.made(tmp_path / "made")
    w.made(tmp_path / "made", by=frozenset({"a1"}))
    with w.writing(tmp_path / "ran", by=frozenset({"a2"})):
        w._deliver(
            [
                Heard("created", tmp_path / "made"),
                Heard("created", tmp_path / "x"),
                Heard("created", tmp_path / "ran"),
                # JIG's temporary files are never news.
                Heard("created", tmp_path / "x.json.0a1b2c3d.tmp"),
                Heard("created", tmp_path / ".x.abc.jig-tmp"),
            ]
        )
    # JIG's own, told of and by the automations whose runs made it (file triggers'); what a
    # program it ran wrote, by its automation but untold; the rest from outside.
    assert [(h.path.name, h.by, h.told) for h in got] == [
        ("made", frozenset({"a1"}), True),
        ("ran", frozenset({"a2"}), False),
        ("x", frozenset(), False),
    ]
    assert w.made_by(tmp_path / "ran" / "out.png") == frozenset({"a2"})
    later = time.monotonic() + watching.OWN_SECONDS + 1
    monkeypatch.setattr(watching.time, "monotonic", lambda: later)
    w._deliver([Heard("changed", tmp_path / "made")])
    assert [(h.path.name, h.by, h.told) for h in got][3:] == [("made", frozenset(), False)]
    assert w.made_by(tmp_path / "ran") == frozenset()


def test_thousands_of_jigs_own_writes_are_heard_quickly(tmp_path):
    """A large import writes thousands of files and is heard writing each: each heard path is
    looked up by itself and its folders, not against every path JIG wrote (H133), and a folder
    JIG wrote counts for what's inside it."""
    w = Watching()
    w.set("own", [Place(tmp_path, 1)])
    got: list = []
    w.heard = got.extend
    paths = [tmp_path / f"w{i}.json" for i in range(5000)]
    w.made(*paths)
    w.made(tmp_path / "skill")
    start = time.monotonic()
    w._deliver([Heard("created", p) for p in paths] + [Heard("created", tmp_path / "skill" / "a")])
    assert time.monotonic() - start < 2
    assert len(got) == 5001 and all(h.told for h in got)


def test_a_change_while_the_places_change_is_heard(watched):
    _c, ops, here, seen = watched
    other = here.parent / "other"
    other.mkdir()
    loop = ops.watching.loop
    # Changes keep coming while a window shows other folders, each making the notifier again.
    for i in range(6):
        (here / f"f{i}.txt").write_text("x")
        places = [Place(here), Place(other)] if i % 2 else [Place(other)]
        loop.call_soon_threadsafe(ops.watching.set, "shown:another", places)
        time.sleep(0.02)
    for i in range(6):
        until(lambda i=i: outside(seen, here / f"f{i}.txt"))


def test_a_shown_folder_deleted_and_made_again_is_watched_again(watched):
    _c, ops, here, seen = watched
    for p in here.iterdir():
        p.unlink()
    here.rmdir()
    until(lambda: str(here) not in ops.watching.opened())
    here.mkdir()
    until(lambda: str(here) in ops.watching.opened())
    (here / "back.txt").write_text("x")
    until(lambda: outside(seen, here / "back.txt"))


@pytest.mark.parametrize(
    ("error", "setting"),
    [
        (OSError(28, "No space left on device"), "max_user_watches"),
        (RuntimeError("Too many open files (os error 24)"), "max_user_instances"),
    ],
)
def test_running_out_of_watches_polls_instead_said_once(tmp_path, monkeypatch, error, setting):
    made: list = []

    real = notifier.RustNotify

    def notify(paths, debug, polling, delay, recursive, denied):
        made.append(polling)
        if not polling:
            raise error
        return real(paths, debug, polling, delay, recursive, denied)

    monkeypatch.setattr(notifier, "RustNotify", notify)
    (tmp_path / "files").mkdir()
    with client(tmp_path) as c:
        ops = state(c).ops
        seen: list = []
        ops.listeners.add(seen.append)
        ops.watch_shown("w", [str(tmp_path / "files")])
        until(lambda: str(tmp_path / "files") in ops.watching.opened())
        (tmp_path / "files" / "polled.txt").write_text("x")
        until(lambda: outside(seen, tmp_path / "files" / "polled.txt"))
        count = len(made)
        ops.watch_shown("v", [str(tmp_path)])
        until(lambda: len(made) > count)
        said = until(lambda: [e for e in state(c).log.entries if "Too many" in e["message"]])
        time.sleep(0.2)
        assert len(said) == 1 and f"fs.inotify.{setting}" in said[0]["message"]
    # Told at first, then polled from then on.
    assert made[0] is False and made[count:] == [True] * (len(made) - count)


def test_polling_everywhere_is_said_at_start(tmp_path):
    with client(tmp_path, environ={"JIG_WATCH_POLLING": "1"}) as c:
        assert state(c).ops.watching.polling
        assert any("JIG_WATCH_POLLING" in e["message"] for e in state(c).log.entries)


def project_items(c, ref: str) -> dict:
    return {i["path"]: i["missing"] for i in c.get(f"/api/projects/{ref}/items").json()["items"]}


def test_a_projects_pointer_follows_a_move_outside_jig(tmp_path):
    (tmp_path / "here").mkdir()
    (tmp_path / "here" / "plan.txt").write_text("x")
    (tmp_path / "here" / "notes").mkdir()
    with client(tmp_path) as c:
        ops = state(c).ops
        p = c.post("/api/projects", json={"name": "Garden"}).json()
        paths = [str(tmp_path / "here" / "plan.txt"), str(tmp_path / "here" / "notes")]
        assert c.post(f"/api/projects/{p['id']}/items", json={"paths": paths}).status_code == 200
        until(lambda: str(tmp_path / "here") in ops.watching.opened())
        seen: list = []
        ops.listeners.add(seen.append)
        (tmp_path / "here" / "plan.txt").rename(tmp_path / "here" / "plan 2.txt")
        (tmp_path / "here" / "notes").rename(tmp_path / "here" / "old notes")
        want = {str(tmp_path / "here" / "plan 2.txt"), str(tmp_path / "here" / "old notes")}
        until(lambda: set(project_items(c, p["id"])) == want)
        moved = [e for e in seen if e.get("what") == "projects"]
        assert moved and moved[0]["by"]["text"] == "outside JIG"
        # Watched where they are now.
        until(lambda: str(tmp_path / "here" / "plan 2.txt") in ops._pointed.files)


def test_a_missing_pointer_is_found_again_when_its_file_comes_back(tmp_path):
    (tmp_path / "here").mkdir()
    plan = tmp_path / "here" / "plan.txt"
    plan.write_text("x")
    with client(tmp_path) as c:
        ops = state(c).ops
        p = c.post("/api/projects", json={"name": "Garden"}).json()
        c.post(f"/api/projects/{p['id']}/items", json={"paths": [str(plan)]})
        until(lambda: str(tmp_path / "here") in ops.watching.opened())
        seen: list = []
        ops.listeners.add(seen.append)

        def told() -> list:
            return [e for e in seen if e.get("what") == "projects" and e["key"] == p["key"]]

        plan.unlink()
        until(told)
        assert project_items(c, p["id"]) == {str(plan): True}
        seen.clear()
        plan.write_text("back")
        until(told)
        assert project_items(c, p["id"]) == {str(plan): False}


# ── JIG's own folders ──────────────────────────────────────────────────────────


def test_a_workflow_saved_outside_jig_is_announced_as_saved(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        seen: list = []
        ops.listeners.add(seen.append)
        doc = workflow({"root": group([], [])}).dump() | {"id": "garden", "name": "Allotment"}
        path = ops.paths.workflows / "garden.json"
        path.write_text(json.dumps(doc))

        def saved() -> list:
            return [e for e in seen if e.get("what") == "workflow" and e["id"] == "garden"]

        until(saved)
        assert saved()[0]["action"] == "saved" and saved()[0]["by"]["kind"] == "outside"
        listed = {w["id"]: w["name"] for w in c.get("/api/workflows").json()}
        assert listed["garden"] == "Allotment"
        path.unlink()
        until(lambda: saved()[-1]["action"] == "deleted")


def test_a_workflow_that_cant_be_read_is_said_in_info(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        (ops.paths.workflows / "broken.json").write_text("{ not json")
        said = until(lambda: [e for e in state(c).log.entries if "broken.json" in e["message"]])
        assert "can't be read" in said[0]["message"]
        assert said[0]["level"] == "warning"
        assert c.get("/api/workflows").status_code == 200


def names(c, kind: str) -> list[str]:
    return [a["name"] for a in c.get("/api/assets").json()["assets"] if a["type"] == kind]


def test_prompts_and_skills_changed_outside_jig_are_announced(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        seen: list = []
        ops.listeners.add(seen.append)
        (ops.paths.prompts / "haiku.md").write_text("---\nid: haiku\nname: Haiku\n---\nA haiku")
        prompt = until(lambda: [e for e in seen if e.get("what") == "prompt"])[0]
        assert prompt["key"] == "prompt:haiku" and prompt["by"]["kind"] == "outside"
        assert prompt["action"] == "created"
        until(lambda: [e for e in seen if e.get("what") == "assets"])
        assert "Haiku" in names(c, "prompt")
        seen.clear()
        (ops.paths.skills / "tidy").mkdir()
        (ops.paths.skills / "tidy" / "SKILL.md").write_text("---\nname: Tidy\n---\nTidy up.")
        until(lambda: [e for e in seen if e.get("what") == "assets"])
        until(lambda: "Tidy" in names(c, "skill"))
        # A file that isn't text is said, and doesn't stop the rest being listed.
        (ops.paths.prompts / "odd.md").write_bytes(b"\xff\xfe\x00bad")
        until(lambda: [e for e in state(c).log.entries if "odd.md" in e["message"]])
        assert "Haiku" in names(c, "prompt")


def test_jigs_own_writes_to_its_folders_arent_heard_again(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        seen: list = []
        ops.listeners.add(seen.append)
        doc = workflow({"root": group([], [])}).dump() | {"id": "garden", "name": "Garden"}
        assert c.put("/api/workflows/garden", json=doc).status_code == 200
        made = c.post("/api/prompts", json={"name": "Note"}).json()
        c.patch(f"/api/prompts/{made['key']}", json={"template": "Changed"})
        skill = c.post("/api/skills", json={"name": "Sweep"}).json()
        c.delete(f"/api/skills/{skill['key']}")
        # Something outside afterwards is heard, so what JIG did would have been by now.
        (ops.paths.prompts / "later.md").write_text("later")
        until(lambda: [e for e in seen if e.get("key") == "prompt:later"])
        heard = [e for e in seen if e.get("what") in ("prompt", "workflow")]
        assert [e.get("key", e.get("id")) for e in heard if e["by"]["kind"] == "outside"] == [
            "prompt:later"
        ]
        assert not [e for e in state(c).log.entries if "can't be read" in e["message"]]


def test_jigs_folders_are_watched_again_after_delete_everything(tmp_path, monkeypatch):
    # What JIG did is its own for a second, not five, so what's done after is heard sooner.
    monkeypatch.setattr(watching, "OWN_SECONDS", 1.0)
    with client(tmp_path) as c:
        ops = state(c).ops
        until(lambda: str(ops.paths.prompts) in ops.watching.opened())
        seen: list = []
        ops.listeners.add(seen.append)
        assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
        # What went, and the defaults brought back, are JIG's own.
        until(lambda: [e for e in seen if e.get("what") == "reset"])
        time.sleep(1.5)
        assert not [e for e in seen if e.get("by", {}).get("kind") == "outside"]
        (ops.paths.prompts / "after.md").write_text("after")
        until(lambda: [e for e in seen if e.get("key") == "prompt:after"])

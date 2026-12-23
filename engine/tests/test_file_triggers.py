"""The File changed trigger (docs/architecture/file-watching.md#the-trigger): a file created,
changed or deleted in a folder, to a depth and matching a pattern, runs an automation once it has
stopped growing; not for its own runs' writes; and what changed while JIG was down is skipped or
run for each."""

from __future__ import annotations

import os
import time

import pytest
from helpers import state
from test_operations import client
from test_watching import until

from jig.automations import Trigger, describe
from jig.automations import file_changes as fc
from jig.files.notifier import Notifier
from jig.operations import Operations
from jig.operations import file_triggers as ft


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """A file is written once it has stayed the same for a moment, not two seconds."""
    monkeypatch.setattr(ft, "SETTLE", 0.3)
    monkeypatch.setattr(ft, "LOOK", 0.05)


def words(t, names=None) -> str:
    """A trigger in words, as its English reads."""
    return str(describe(t, names))


def automation(c, folder, name: str = "Inbox", **trigger) -> dict:
    made = c.post(
        "/api/automations",
        json={
            "name": name,
            "enabled": True,  # with nothing to run, it would start disabled
            "triggers": [{"kind": "file_changed", "folder": str(folder), **trigger}],
        },
    )
    assert made.status_code == 200, made.text
    return made.json()


def firing(c) -> list[tuple[str, dict]]:
    fired: list[tuple[str, dict]] = []
    state(c).ops.automations.fire = lambda a, t, e: fired.append((a.name, e))
    return fired


def watching(c, folder) -> None:
    ops = state(c).ops
    until(lambda: str(folder) in ops.watching.opened() and ops.file_triggers.watched)


def test_the_trigger_in_words_and_what_it_takes(tmp_path):
    t = Trigger.model_validate(
        {
            "kind": "file_changed",
            "folder": " ~/Inbox ",
            "pattern": "*.pdf, *.PNG",
            "depth": -1,
            "changes": ["deleted", "created", "created"],
            "missed": "run_once",
        }
    )
    assert t.dump() == {
        "id": t.id,
        "kind": "file_changed",
        "folder": "~/Inbox",
        "pattern": "*.pdf, *.PNG",
        "depth": -1,
        "changes": ["created", "deleted"],
        "missed": "run_each",
    }
    assert words(t) == (
        "when a file is created or deleted in “~/Inbox” or its subfolders, named *.pdf, *.PNG"
    )
    assert words(Trigger(kind="file_changed")) == ("when a file changes in a folder not chosen yet")
    assert Trigger(kind="file_changed").folder == ""
    assert Trigger(kind="mail_received").folder == "inbox"
    every = Trigger(kind="file_changed", folder="in", depth=2, changes=[])
    assert words(every) == "never (no changes chosen)"
    every.changes = ["created", "changed", "deleted"]
    assert words(every) == "when a file changes in “in” or subfolders 2 deep"
    assert fc.takes_name(t, "scan.PDF") and fc.takes_name(t, "a.png")
    for name in ("a.txt", ".hidden.pdf", "big.pdf.part", "x.crdownload", "~$doc.pdf"):
        assert not fc.takes_name(t, name)
    one = Trigger(kind="file_changed", folder="in", depth=1)
    root = tmp_path
    assert fc.relative(one, root, root / "a" / "b.txt") == "a/b.txt"
    assert fc.relative(one, root, root / "a" / "b" / "c.txt") is None
    assert fc.relative(one, root, root / ".git" / "c.txt") is None
    assert fc.relative(one, root, tmp_path.parent / "x") is None
    was = {"a": (1, 1.0), "b": (1, 2.0), "gone": (1, 1.0)}
    now = {"a": (1, 1.0), "b": (2, 3.0), "new": (5, 0.5)}
    assert fc.differences(was, now) == [
        ("created", "new", 0.5),
        ("changed", "b", 3.0),
        ("deleted", "gone", None),
    ]


def test_a_file_created_changed_and_deleted_runs_it(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "old.pdf").write_text("there before")
    with client(tmp_path) as c:
        automation(c, inbox, pattern="*.pdf", changes=["created", "changed", "deleted"])
        fired = firing(c)
        watching(c, inbox)
        for name in ("note.txt", ".hidden.pdf", "big.pdf.part"):
            (inbox / name).write_text("not taken")
        (inbox / "scan.pdf").write_text("from a scanner")
        until(lambda: fired)
        name, event = fired[0]
        assert name == "Inbox"
        assert event["path"] == str(inbox / "scan.pdf")
        assert event["folder"] == str(inbox) and event["name"] == "scan.pdf"
        assert event["change"] == "created" and event["time"]
        (inbox / "old.pdf").write_text("changed outside")
        until(lambda: len(fired) == 2)
        assert fired[1][1]["change"] == "changed" and fired[1][1]["name"] == "old.pdf"
        (inbox / "scan.pdf").unlink()
        until(lambda: len(fired) == 3)
        assert fired[2][1]["change"] == "deleted" and fired[2][1]["name"] == "scan.pdf"
        time.sleep(0.6)
        assert len(fired) == 3


def test_a_file_runs_it_once_it_stops_growing(tmp_path, monkeypatch):
    monkeypatch.setattr(ft, "SETTLE", 0.8)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    with client(tmp_path) as c:
        automation(c, inbox)
        fired = firing(c)
        watching(c, inbox)
        with (inbox / "big.bin").open("wb") as f:
            for _ in range(5):
                f.write(b"x" * 1000)
                f.flush()
                os.fsync(f.fileno())
                time.sleep(0.3)
            assert not fired
        until(lambda: fired)
        assert len(fired) == 1 and fired[0][1]["change"] == "created"


def test_its_own_runs_writes_dont_run_it_but_anothers_do(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    with client(tmp_path) as c:
        ops = state(c).ops
        tidy = automation(c, inbox, "Tidy")
        automation(c, inbox, "Other")
        fired = firing(c)
        watching(c, inbox)
        by_tidy = {"kind": "run", "run": "r1", "source": {"kind": "automation", "id": tidy["id"]}}
        ops.write_file(inbox / "tidied.txt", "made by its own run", cause=by_tidy)
        until(lambda: fired)
        time.sleep(0.6)
        assert [n for n, _ in fired] == ["Other"]
        fired.clear()
        ops.write_file(inbox / "by-you.txt", "made in JIG")
        until(lambda: len(fired) == 2)
        assert sorted(n for n, _ in fired) == ["Other", "Tidy"]


def test_a_run_started_by_its_run_counts_as_its_own(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        assert ops.runs is not None

        class Run:
            source = {"kind": "automation", "id": "a1"}

        ops.runs.runs["parent"] = Run()  # type: ignore[assignment]
        child = {"kind": "run", "run": "child", "source": {"kind": "run", "run": "parent"}}
        assert ops._automations_behind(child) == frozenset({"a1"})
        assert ops._automations_behind({"kind": "user"}) == frozenset()
        loop = {"kind": "run", "source": {"kind": "run", "run": "gone"}}
        assert ops._automations_behind(loop) == frozenset()
        del ops.runs.runs["parent"]


def test_subfolders_to_its_depth_and_a_folder_moved_in(tmp_path):
    inbox = tmp_path / "inbox"
    (inbox / "a" / "b").mkdir(parents=True)
    outside = tmp_path / "elsewhere"
    (outside / "sub").mkdir(parents=True)
    (outside / "sub" / "in.txt").write_text("moved in with its folder")
    with client(tmp_path) as c:
        automation(c, inbox, depth=1)
        fired = firing(c)
        watching(c, inbox)
        (inbox / "a" / "b" / "too-deep.txt").write_text("x")
        (inbox / "a" / "one-down.txt").write_text("x")
        until(lambda: fired)
        outside.joinpath("sub").rename(inbox / "sub")
        until(lambda: len(fired) == 2)
        time.sleep(0.6)
        assert [e["path"] for _, e in fired] == [
            str(inbox / "a" / "one-down.txt"),
            str(inbox / "sub" / "in.txt"),
        ]


def test_a_file_written_before_its_folder_is_watched_runs_it(tmp_path, monkeypatch):
    """A trigger starts from its folder as it is before the watcher has it (B66): what's written
    in between is found as it's looked at again once it does."""
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    opening = Notifier._open

    def slowly(notifier, paths):
        time.sleep(0.5)
        return opening(notifier, paths)

    monkeypatch.setattr(Notifier, "_open", slowly)
    with client(tmp_path) as c:
        ops = state(c).ops
        made = automation(c, inbox, pattern="*.txt")
        fired = firing(c)
        tid = made["triggers"][0]["id"]
        until(lambda: tid in ops.file_triggers.state)
        assert str(inbox) not in ops.watching.opened()
        (inbox / "early.txt").write_text("before the watcher")
        until(lambda: fired)
        assert fired[0][1]["name"] == "early.txt" and fired[0][1]["change"] == "created"


def test_a_folder_not_there_yet_is_watched_once_it_is(tmp_path):
    inbox = tmp_path / "later"
    with client(tmp_path) as c:
        ops = state(c).ops
        automation(c, inbox)
        fired = firing(c)
        # Its folder's folder is watched, to hear it come.
        until(lambda: inbox in ops.file_triggers.missing)
        until(lambda: str(tmp_path) in ops.watching.opened())
        inbox.mkdir()
        until(lambda: str(inbox) in ops.watching.opened())
        (inbox / "first.txt").write_text("x")
        until(lambda: fired)
        assert fired[0][1]["name"] == "first.txt"


def test_changes_while_jig_was_down_are_skipped_or_run_for_each(tmp_path, monkeypatch):
    skip, each = tmp_path / "skip", tmp_path / "each"
    for folder in (skip, each):
        folder.mkdir()
        (folder / "kept.txt").write_text("there")
        (folder / "gone.txt").write_text("there")
    with client(tmp_path) as c:
        automation(c, skip, "Skips", changes=["created", "deleted"])
        a = automation(c, each, "Runs", changes=["created", "deleted"], missed="run_each")
    assert (tmp_path / "data" / "file-triggers.json").exists()
    for folder in (skip, each):
        (folder / "gone.txt").unlink()
        (folder / "kept.txt").write_text("changed, not a change it takes")
        (folder / "new.txt").write_text("came while JIG was down")
    fired: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        Operations, "fire_automation", lambda self, a, t, e, cause=None: fired.append((a.name, e))
    )
    with client(tmp_path) as c:
        assert [(n, e["change"], e["name"]) for n, e in fired] == [
            ("Runs", "created", "new.txt"),
            ("Runs", "deleted", "gone.txt"),
        ]
        listed = {x["name"]: x for x in c.get("/api/automations").json()["automations"]}
        assert listed["Skips"]["history"][0]["status"] == "missed"
        assert not listed["Runs"]["history"]
        # Enabled again, it starts from the folder as it is.
        assert c.patch(f"/api/automations/{a['id']}", json={"enabled": False}).status_code == 200
    (each / "while-off.txt").write_text("x")
    fired.clear()
    with client(tmp_path) as c:
        assert c.patch(f"/api/automations/{a['id']}", json={"enabled": True}).status_code == 200
        watching(c, each)
        assert not fired


def test_its_own_runs_writes_heard_before_theyre_said_dont_run_it(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    with client(tmp_path) as c:
        ops = state(c).ops
        tidy = automation(c, inbox, "Tidy")
        automation(c, inbox, "Other")
        fired = firing(c)
        watching(c, inbox)
        by_tidy = {"kind": "run", "run": "r1", "source": {"kind": "automation", "id": tidy["id"]}}
        # A program its run started writes and keeps running past the file's settling.
        with ops._writing(by_tidy, inbox):
            (inbox / "converted.png").write_text("written by convert")
            until(lambda: fired)
            time.sleep(0.6)
        # An operation in a thread writes, and says what it made only after it's heard.
        (inbox / "extracted.txt").write_text("from an archive")
        time.sleep(0.15)
        ops._wrote_files(by_tidy, inbox / "extracted.txt")
        until(lambda: len(fired) == 2)
        time.sleep(0.6)
        assert [(n, e["name"]) for n, e in fired] == [
            ("Other", "converted.png"),
            ("Other", "extracted.txt"),
        ]


def test_a_folder_not_there_at_start_keeps_its_files_until_it_comes(tmp_path, monkeypatch):
    inbox, away = tmp_path / "inbox", tmp_path / "unmounted"
    inbox.mkdir()
    (inbox / "kept.txt").write_text("there")
    with client(tmp_path) as c:
        automation(c, inbox, "Runs", changes=["created", "deleted"], missed="run_each")
    inbox.rename(away)
    (away / "new.txt").write_text("came while JIG was down")
    fired: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        Operations, "fire_automation", lambda self, a, t, e, cause=None: fired.append((a.name, e))
    )
    with client(tmp_path) as c:
        ops = state(c).ops
        until(lambda: inbox in ops.file_triggers.missing)
        # Not taken for every file deleted.
        assert not fired
        tid = next(iter(ops.file_triggers.state))
        assert list(ops.file_triggers.state[tid]["files"]) == ["kept.txt"]
        away.rename(inbox)
        until(lambda: fired)
        time.sleep(0.6)
        assert [(e["change"], e["name"]) for _, e in fired] == [("created", "new.txt")]


def test_a_folder_that_comes_with_files_in_it_brings_them(tmp_path):
    inbox, synced = tmp_path / "inbox", tmp_path / "synced"
    synced.mkdir()
    (synced / "a.pdf").write_text("already in it")
    with client(tmp_path) as c:
        ops = state(c).ops
        automation(c, inbox)
        fired = firing(c)
        until(lambda: inbox in ops.file_triggers.missing)
        until(lambda: str(tmp_path) in ops.watching.opened())
        synced.rename(inbox)
        until(lambda: fired)
        assert [e["name"] for _, e in fired] == ["a.pdf"]
        time.sleep(0.6)
        assert len(fired) == 1


def test_a_folder_deleted_and_made_again_is_still_watched(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    with client(tmp_path) as c:
        ops = state(c).ops
        automation(c, inbox)
        fired = firing(c)
        watching(c, inbox)
        inbox.rmdir()
        inbox.mkdir()
        time.sleep(0.5)
        until(lambda: str(inbox) in ops.watching.opened())
        (inbox / "after.txt").write_text("x")
        until(lambda: fired)
        assert [e["name"] for _, e in fired] == ["after.txt"]

"""No silent overwrites (docs/library/sharing/packages.md#what-a-package-cant-do): an import writes
only under ids JIG gives, never over a folder that holds something else, and asks before replacing a
task list, an empty one too; Remove keeps what it can't delete. A background picture is written
only under a background's name, and none with Background pictures off."""

from __future__ import annotations

from helpers import state, uploaded
from test_import_export import client, doc
from test_import_list import listed, ok, package
from test_package_sizes import package as zipped


def test_an_id_jig_doesnt_give_is_refused(tmp_path):
    c = client(tmp_path)
    ws = {"id": "ws_abc", "name": "Mine", "root": {}}
    for bad in ("ws.abc", "ws_abc\n", "../ws_abc", "x" * 65):
        got = c.post("/api/import/inspect", json={"data": package(workspaces={bad: ws})})
        assert got.status_code == 400 and "has an id JIG doesn't give" in got.text, bad
    got = c.post(
        "/api/import",
        json={"allow_untrusted": True, "data": package(workflows={"a.b": doc("a.b", "A")})},
    )
    assert got.status_code == 400 and listed(c) == []


SKILL = "---\nid: {}\nname: {}\ndescription: Does things\n---\nDo it.\n"


def test_a_folder_holding_another_skill_is_never_replaced(tmp_path):
    c = client(tmp_path)
    # A skill renamed by hand: its folder is `tidy`, its SKILL.md says `sweep`.
    theirs = tmp_path / "data" / "skills" / "tidy"
    theirs.mkdir(parents=True)
    (theirs / "SKILL.md").write_text(SKILL.format("sweep", "Sweep"))
    (theirs / "notes.txt").write_text("keep me")
    ok(
        c.post(
            "/api/import",
            json={
                "allow_untrusted": True,
                "data": package(skills={"tidy": SKILL.format("tidy", "Tidy")}),
            },
        )
    )
    assert (theirs / "notes.txt").read_text() == "keep me"
    assert ok(c.get("/api/skills/sweep"))["name"] == "Sweep"
    assert ok(c.get("/api/skills/tidy"))["name"] == "Tidy"
    # Removing the import deletes the skill it added, not the folder named by its id.
    [imp] = listed(c)
    done = ok(c.delete(f"/api/imports/{imp['id']}"))
    assert [t["id"] for t in done["removed"]] == ["tidy"]
    assert c.get("/api/skills/tidy").status_code == 404
    assert (theirs / "notes.txt").read_text() == "keep me"
    assert ok(c.get("/api/skills/sweep"))["name"] == "Sweep"


def test_an_empty_task_list_the_inbox_too_is_a_clash(tmp_path):
    c = client(tmp_path)
    inbox = {"id": "inbox", "name": "Theirs", "tasks": [{"id": "t1", "title": "Theirs"}]}
    data = package(tasks={"inbox": inbox})
    asked = ok(c.post("/api/import", json={"allow_untrusted": True, "data": data}))
    assert [x["id"] for x in asked["conflicts"]] == ["inbox"]
    ok(c.post("/api/import", json={"allow_untrusted": True, "data": data, "conflict": "replace"}))
    assert [t.title for t in state(c).ops.tasks.lists["inbox"].tasks] == ["Theirs"]
    # Remove puts the empty Inbox back as it was, rather than failing to delete it.
    [imp] = listed(c)
    done = ok(c.delete(f"/api/imports/{imp['id']}"))
    assert [t["id"] for t in done["put_back"]] == ["inbox"]
    assert done["kept"] == []
    assert state(c).ops.tasks.lists["inbox"].tasks == []


def test_window_backgrounds_only_under_a_backgrounds_name(tmp_path):
    import hashlib
    import io

    from PIL import Image

    kept = io.BytesIO()
    Image.new("RGB", (1, 1)).save(kept, "PNG")
    png = kept.getvalue()  # a picture named by its content, as packages carry them
    good = f"background-{hashlib.sha256(png).hexdigest()[:12]}.png"
    inside = {f"window/backgrounds/{good}": png, "window/backgrounds/page.html": b"<script>"}
    c = client(tmp_path / "here")
    folder = state(c).ops.paths.backgrounds
    path = zipped(tmp_path / "p.jig", inside)
    for backgrounds, want in ((False, []), (True, [good])):
        source = uploaded(c, path.read_bytes())
        ok(
            c.post(
                "/api/import", json={"allow_untrusted": True, **source, "backgrounds": backgrounds}
            )
        )
        assert sorted(p.name for p in folder.glob("*")) == want

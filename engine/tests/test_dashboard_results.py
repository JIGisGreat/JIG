"""Workflow forms' last results kept past the session, with Keep Results on
(docs/editors/dashboard/placements.md#results, `jig/dashboard_results.py`)."""

import base64
import json
from types import SimpleNamespace

from helpers import state, unzipped, uploaded
from test_agents import client, save, wait_run
from test_assets import ADD_TEN, doc
from test_dashboards import make_dashboard

from jig.sharing.kinds import JSON_VERSION

IMAGE = "image:0123456789abcdef"
SOURCE = "lib:addten:root"


def form(keep: bool = True, pid: str = "f") -> dict:
    return {"id": pid, "source": "lib:addten:root", "values": {"x": 5}, "keep_results": keep}


def run_form(c, d: dict, pid: str = "f", **body) -> None:
    res = c.post(f"/api/dashboards/{d['id']}/placements/{pid}/run", json=body)
    assert res.status_code == 200, res.text
    wait_run(c, res.json()["run"])


def placed(c, d: dict) -> dict[str, dict]:
    got = c.get(f"/api/dashboards/{d['id']}").json()
    return {p["id"]: p for p in got["placements"]}


def results_file(tmp_path, d: dict):
    return tmp_path / "data" / "dashboards" / d["id"] / "results.json"


def test_a_form_keeps_its_last_results_past_a_restart_when_asked(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        d = make_dashboard(c, placements=[form(), form(False, "g")])
        assert placed(c, d)["f"]["keep_results"] is True
        assert "kept" not in placed(c, d)["f"]  # nothing run yet
        run_form(c, d)
        run_form(c, d, "g")
        shown = placed(c, d)
        assert shown["f"]["kept"]["outputs"] == {"y": 15}
        assert "kept" not in shown["g"] and shown["g"]["keep_results"] is False
        # A newer run replaces them.
        run_form(c, d, inputs={"x": 1})
        assert placed(c, d)["f"]["kept"]["outputs"] == {"y": 11}
        # The list's dashboards don't read them.
        listed = c.get("/api/dashboards").json()["dashboards"]
        assert "kept" not in listed[0]["placements"][0]
    # The app made again over the same folder: they come back.
    with client(tmp_path) as c:
        assert placed(c, d)["f"]["kept"]["outputs"] == {"y": 11}


def test_kept_results_go_with_the_switch_the_form_and_the_dashboard(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        d = make_dashboard(c, placements=[form(), form(pid="g")])
        run_form(c, d)
        run_form(c, d, "g")
        path = results_file(tmp_path, d)
        assert path.is_file()
        # The switch off: its results go, the other's stay.
        res = c.patch(
            f"/api/dashboards/{d['id']}", json={"placements": [form(False), form(pid="g")]}
        )
        assert res.status_code == 200, res.text
        shown = placed(c, d)
        assert "kept" not in shown["f"] and shown["g"]["kept"]["outputs"] == {"y": 15}
        # On again, it has none until it runs.
        c.patch(f"/api/dashboards/{d['id']}", json={"placements": [form(), form(pid="g")]})
        assert "kept" not in placed(c, d)["f"]
        # Removed: the last goes, and so does the file.
        c.patch(f"/api/dashboards/{d['id']}", json={"placements": [form()]})
        assert not path.exists()
        run_form(c, d)
        assert path.is_file()
        assert c.delete(f"/api/dashboards/{d['id']}").status_code == 200
        assert not path.exists()
        deleted = tmp_path / "data" / "dashboards" / ".deleted" / d["id"]
        assert not (deleted / "results.json").exists()


def test_a_form_given_another_workflow_lets_go_of_the_first_ones(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        save(c, doc("other", {"root": ADD_TEN}, name="Other"))
        d = make_dashboard(c, placements=[form()])
        run_form(c, d)
        other = {**form(), "source": "lib:other:root"}
        res = c.patch(f"/api/dashboards/{d['id']}", json={"placements": [other]})
        assert res.status_code == 200, res.text
        assert "kept" not in placed(c, d)["f"]
        assert not results_file(tmp_path, d).exists()
        # A run of the first, ending after the change, isn't kept either.
        late = SimpleNamespace(status="succeeded", outputs={"y": 1}, queued_at=10**12)
        state(c).ops._results_of(d["id"], "f", SOURCE, late)
        assert "kept" not in placed(c, d)["f"]


def test_a_failed_run_lets_go_of_them_and_a_stopped_one_leaves_them(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        d = make_dashboard(c, placements=[form()])
        ops.kept_results.keep(d["id"], "f", {"y": 1}, 0, SOURCE)
        cancelled = SimpleNamespace(status="cancelled", outputs=None, queued_at=1)
        ops._results_of(d["id"], "f", SOURCE, cancelled)
        assert placed(c, d)["f"]["kept"]["outputs"] == {"y": 1}
        failed = SimpleNamespace(status="failed", outputs=None, queued_at=2)
        ops._results_of(d["id"], "f", SOURCE, failed)
        assert "kept" not in placed(c, d)["f"]


def test_an_older_run_ending_last_leaves_the_newer_ones_results(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        d = make_dashboard(c, placements=[form()])

        def ended(queued_at: float, y: int | None) -> None:
            status, outputs = ("failed", None) if y is None else ("succeeded", {"y": y})
            run = SimpleNamespace(status=status, outputs=outputs, queued_at=queued_at)
            ops._results_of(d["id"], "f", SOURCE, run)

        ended(2, 2)
        ended(1, 1)
        assert placed(c, d)["f"]["kept"]["outputs"] == {"y": 2}
        ended(1.5, None)  # nor does an older failure let go of them
        assert placed(c, d)["f"]["kept"]["outputs"] == {"y": 2}
        ended(4, None)
        ended(3, 3)  # nor bring back what a newer failure let go
        assert "kept" not in placed(c, d)["f"]


def test_the_sweep_keeps_what_kept_results_name_until_they_go(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        d = make_dashboard(c, placements=[form()])
        ops.kept_results.keep(d["id"], "f", {"picture": IMAGE}, 0, SOURCE)
        assert IMAGE.removeprefix("image:") in ops.images_in_use()
        c.patch(f"/api/dashboards/{d['id']}", json={"placements": [form(False)]})
        assert IMAGE.removeprefix("image:") not in ops.images_in_use()


def test_a_widget_or_an_area_never_keeps_results_and_delete_everything_clears_them(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(
            c,
            placements=[
                form(),
                {"id": "a", "source": "area", "keep_results": True},
                {"id": "w", "source": "layout:nope", "keep_results": True},
            ],
        )
        shown = placed(c, d)
        assert shown["a"]["keep_results"] is False and shown["w"]["keep_results"] is False
        state(c).ops.kept_results.keep(d["id"], "f", {"y": 1}, 0, SOURCE)
        res = c.post("/api/delete-everything", json={"confirm": "delete everything"})
        assert res.status_code == 200, res.text
        assert not results_file(tmp_path, d).exists()


def test_an_export_leaves_them_out_and_an_import_over_the_dashboard_drops_them(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(c, placements=[form()])
        state(c).ops.kept_results.keep(d["id"], "f", {"y": 1}, 0, SOURCE)
        pkg = unzipped(c.post("/api/export", json={"items": [d["key"]]}))
        assert "results.json" not in str(pkg.get("files")) and "kept" not in str(pkg["contents"])
        c.patch(f"/api/dashboards/{d['id']}", json={"name": "Changed"})  # so it replaces
        source = uploaded(c, pkg["zip"])
        res = c.post("/api/import", json={"allow_untrusted": True, **source, "conflict": "replace"})
        assert res.status_code == 200, res.text
        assert c.get(f"/api/dashboards/{d['id']}").json()["name"] == "Home"
        assert placed(c, d)["f"]["keep_results"] is True and "kept" not in placed(c, d)["f"]


def test_a_package_never_brings_kept_results(tmp_path):
    with client(tmp_path / "sender") as c:
        d = make_dashboard(c, placements=[form()])
        pkg = unzipped(c.post("/api/export", json={"items": [d["key"]]}))
    planted = json.dumps({"f": {"outputs": {"y": "planted"}, "at": 0}}).encode()
    data = {"format": "jig.package", "version": JSON_VERSION, "kind": "share"}
    data["contents"] = pkg["contents"]
    data["files"] = {f"dashboards/{d['id']}/results.json": base64.b64encode(planted).decode()}
    with client(tmp_path / "receiver") as c:
        res = c.post("/api/import", json={"data": data, "allow_untrusted": True})
        assert res.status_code == 200, res.text
        assert "kept" not in placed(c, d)["f"]
        assert not results_file(tmp_path / "receiver", d).exists()

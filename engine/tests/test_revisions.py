"""Whole-document writes with a revision to expect: the window's layout, a dashboard and a
workflow are refused when written since the caller read them
(docs/architecture/operations/how-it-works.md#whole-document-writes)."""

from test_agents import client
from test_assets import doc, grp
from test_dashboards import make_dashboard


def test_a_layout_save_is_refused_after_another_tab_saved(tmp_path):
    with client(tmp_path) as c:
        first = c.get("/api/layout")
        assert first.headers["x-revision"] == ""  # no layout yet
        a = c.put("/api/layout", params={"expect": ""}, json={"active": "a"})
        assert a.status_code == 200
        # The other tab still holds the first revision: its save is refused, the file kept.
        b = c.put("/api/layout", params={"expect": ""}, json={"active": "b"})
        assert b.status_code == 409 and b.json()["detail"]["code"] == "changed"
        assert c.get("/api/layout").json()["active"] == "a"
        # Given the new revision it goes through, and one with none (an agent, a node) does too.
        now = c.get("/api/layout").headers["x-revision"]
        assert now == a.json()["revision"]
        assert c.put("/api/layout", params={"expect": now}, json={"active": "b"}).status_code == 200
        assert c.put("/api/layout", json={"active": "c"}).status_code == 200
        assert c.get("/api/layout").json()["active"] == "c"


def test_a_dashboard_change_is_refused_once_it_was_written_since(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(c)
        url = f"/api/dashboards/{d['id']}"
        assert d["revision"] and c.get(url).json()["revision"] == d["revision"]
        # An agent adds a placement (no expect); the editor's undo of an older step is refused.
        c.patch(url, json={"gap": 12})
        stale = c.patch(url, json={"name": "Mine", "expect": d["revision"]})
        assert stale.status_code == 409 and stale.json()["detail"]["code"] == "changed"
        assert c.get(url).json()["name"] == "Home"
        now = c.get(url).json()["revision"]
        ok = c.patch(url, json={"name": "Mine", "expect": now})
        assert ok.status_code == 200 and ok.json()["name"] == "Mine"
        assert ok.json()["revision"] != now  # the answer carries the next one to expect


def test_a_workflow_save_is_refused_once_it_was_saved_since(tmp_path):
    with client(tmp_path) as c:
        wf = doc("w1", {"root": grp([], [])})
        first = c.put("/api/workflows/w1", json=wf)
        assert first.status_code == 200 and first.json()["revision"]
        got = c.get("/api/workflows/w1")
        assert got.headers["x-revision"] == first.json()["revision"]
        # Saved elsewhere (another tab, an agent) since this tab read it.
        c.put("/api/workflows/w1", json={**wf, "name": "Elsewhere"})
        old = {"expect": got.headers["x-revision"]}
        stale = c.put("/api/workflows/w1", params=old, json={**wf, "name": "Mine"})
        assert stale.status_code == 409 and stale.json()["detail"]["code"] == "changed"
        assert c.get("/api/workflows/w1").json()["name"] == "Elsewhere"
        now = c.get("/api/workflows/w1").headers["x-revision"]
        ok = c.put("/api/workflows/w1", params={"expect": now}, json={**wf, "name": "Mine"})
        assert ok.status_code == 200 and c.get("/api/workflows/w1").json()["name"] == "Mine"


def _blocked_by_held(job) -> bool:
    """Whether `job` waits while another thread holds `revisions.held`."""
    import threading

    from jig import revisions

    holding, release = threading.Event(), threading.Event()

    def hold():
        with revisions.held:
            holding.set()
            release.wait(5)

    holder = threading.Thread(target=hold)
    holder.start()
    holding.wait(5)
    worker = threading.Thread(target=job)
    worker.start()
    worker.join(0.3)
    waited = worker.is_alive()
    release.set()
    holder.join(5)
    worker.join(5)
    return waited


def test_every_writer_of_a_whole_document_waits_for_the_lock(tmp_path):
    # So a Ctrl+S checked against a revision can't land over a Lock made between its check and
    # its write, nor a Lock over it.
    from helpers import state

    with client(tmp_path) as c:
        ops = state(c).ops
        c.put("/api/workflows/w1", json=doc("w1", {"root": grp([], [])}))
        d = make_dashboard(c, placements=[{"id": "p", "source": "area", "area": {"type": "tasks"}}])
        assert _blocked_by_held(lambda: ops.update_group("w1", "root", name="Renamed"))
        assert _blocked_by_held(lambda: ops.set_catalogue("lib:w1:root", None))
        assert _blocked_by_held(lambda: ops.set_placement_area(d["id"], "p", {"type": "files"}))
        assert _blocked_by_held(lambda: ops.lock_workflow("w1"))
        # A package's or the defaults' write goes through the stores, which take it too.
        wf = ops.library.load("w1")
        assert _blocked_by_held(lambda: ops.store.put(wf.model_copy(update={"locked": False})))
        board = ops.dashboards.get(d["id"])
        assert _blocked_by_held(lambda: ops.dashboards.put(board))


def test_the_revision_a_write_answers_with_is_read_under_the_lock(tmp_path, monkeypatch):
    # Read after the lock was let go, it could be a later writer's, which the next save would
    # then write over unseen.
    import threading

    from helpers import state

    from jig import revisions

    with client(tmp_path) as c:
        ops = state(c).ops
        free: list[bool] = []
        real = ops.store.revision

        def revision(wf_id):
            # Another thread can take the lock only if this one doesn't hold it.
            got: list[bool] = []

            def take():
                got.append(revisions.held.acquire(blocking=False))
                if got[0]:
                    revisions.held.release()

            t = threading.Thread(target=take)
            t.start()
            t.join()
            free.append(got[0])
            return real(wf_id)

        c.put("/api/workflows/w1", json=doc("w1", {"root": grp([], [])}))
        monkeypatch.setattr(ops.store, "revision", revision)
        wf = doc("w1", {"root": grp([], [])})
        assert c.put("/api/workflows/w1", json={**wf, "name": "Again"}).status_code == 200
        assert c.post("/api/workflows/w1/lock").status_code == 200
        assert free and not any(free)


def test_an_area_widgets_save_announces_its_revision_and_the_one_it_replaced(tmp_path):
    from helpers import state

    with client(tmp_path) as c:
        heard: list[dict] = []
        state(c).ops.listeners.add(heard.append)
        d = make_dashboard(c, placements=[{"id": "p", "source": "area", "area": {"type": "tasks"}}])
        made = next(h for h in heard if h["what"] == "dashboards")
        assert made["revision"] == d["revision"]
        url = f"/api/dashboards/{d['id']}/placements/p/area"
        done = c.put(url, json={"type": "files"}).json()
        said = next(h for h in heard if h.get("view"))
        assert said["was"] == d["revision"] and said["revision"] == done["revision"]
        assert done["revision"] == c.get(f"/api/dashboards/{d['id']}").json()["revision"]


def test_a_layout_save_is_announced_and_a_tab_may_follow_its_own_writes(tmp_path):
    from helpers import state

    with client(tmp_path) as c:
        heard: list[dict] = []
        state(c).ops.listeners.add(heard.append)
        mine, theirs = {"x-jig-client": "tab-1"}, {"x-jig-client": "tab-2"}
        first = c.put("/api/layout", params={"expect": ""}, json={"active": "a"}, headers=mine)
        said = [h for h in heard if h["what"] == "window"]
        assert said and said[-1]["revision"] == first.json()["revision"]
        assert said[-1]["by"]["client"] == "tab-1"
        # The save made as the page closes still expects what the tab had before its save in
        # flight: its own write since doesn't refuse it.
        leaving = c.put("/api/layout", params={"expect": ""}, json={"active": "b"}, headers=mine)
        assert leaving.status_code == 200
        # Another tab's is refused, and so is this one's once another tab has written.
        stale = c.put("/api/layout", params={"expect": ""}, json={"active": "c"}, headers=theirs)
        assert stale.status_code == 409
        now = leaving.json()["revision"]
        c.put("/api/layout", params={"expect": now}, json={"active": "d"}, headers=theirs)
        late = c.put("/api/layout", params={"expect": ""}, json={"active": "e"}, headers=mine)
        assert late.status_code == 409 and c.get("/api/layout").json()["active"] == "d"

"""A container's actions and a stack's (docs/editors/containers/managing.md#actions): each through
the API and its node, JIG's own container refused what would stop it, Docker's refusals said plainly
and 304 taken as done, each change logged. Every request reaches the stand-in (`docker_api.py`)."""

from __future__ import annotations

import json

from docker_api import DB, OWN, WEB, ok
from docker_api import stand_in as stand_in
from helpers import link, node, sock, state
from test_operations import client, doc, one, root, run


def logged(c) -> list[str]:
    return [e["message"] for e in state(c).log.entries if "by" in e]


def test_a_container_is_started_stopped_and_more(tmp_path, docker):
    c = client(tmp_path)
    base = "/api/containers/containers"
    got = ok(c.post(f"{base}/db/start"))
    assert got == {"id": DB, "name": "db", "changed": True}
    assert docker.containers[DB]["State"] == "running"
    # Acted on by its id, once it's found by its name.
    assert f"POST /containers/{DB}/start" in docker.seen
    # Started already: 304 is done, nothing changed, nothing logged.
    assert ok(c.post(f"{base}/db/start"))["changed"] is False

    ok(c.post(f"{base}/db/stop", json={"timeout": 3}))
    assert f"POST /containers/{DB}/stop?t=3" in docker.seen
    assert ok(c.post(f"{base}/db/stop"))["changed"] is False
    ok(c.post(f"{base}/web/restart"))
    assert f"POST /containers/{WEB}/restart?t=10" in docker.seen
    ok(c.post(f"{base}/web/pause"))
    assert docker.containers[WEB]["State"] == "paused"
    ok(c.post(f"{base}/web/resume"))
    ok(c.post(f"{base}/web/kill", json={"signal": "sighup"}))
    assert f"POST /containers/{WEB}/kill?signal=SIGHUP" in docker.seen
    renamed = ok(c.post(f"{base}/{WEB[:8]}/rename", json={"name": "site"}))
    assert renamed == {"id": WEB, "name": "site", "was": "web"}

    assert logged(c) == [
        "Started container db",
        "Stopped container db",
        "Restarted container web",
        "Paused container web",
        "Resumed container web",
        "Killed container web",
        "Renamed container web to site",
    ]
    by = [e for e in state(c).log.entries if "by" in e][0]["by"]
    assert by["kind"] == "user"


def test_docker_refusals_are_said_plainly(tmp_path, docker):
    c = client(tmp_path)
    base = "/api/containers/containers"
    gone = c.post(f"{base}/nothing/start")
    assert gone.status_code == 404 and gone.json()["detail"] == "There's no container nothing"
    r = c.post(f"{base}/db/pause")
    assert r.status_code == 400 and r.json()["detail"] == "Container db isn't running"
    r = c.post(f"{base}/web/resume")
    assert r.json()["detail"] == "Container web isn't paused"
    r = c.post(f"{base}/db/rename", json={"name": "web"})
    assert r.json()["detail"] == "There's already a container named web"
    r = c.post(f"{base}/db/rename", json={"name": "../x"})
    assert r.status_code == 400 and "isn't a container's name" in r.json()["detail"]
    r = c.post(f"{base}/web/kill", json={"signal": "KILL; rm"})
    assert r.status_code == 400 and "isn't a signal" in r.json()["detail"]
    r = c.delete(f"{base}/web")
    assert r.status_code == 400
    assert r.json()["detail"] == "Container web is running: stop it first, or remove it with Force"
    # Any other refusal, as Docker says it.
    docker.fail_start.add("db")
    r = c.post(f"{base}/db/start")
    assert (
        r.status_code == 400
        and r.json()["detail"] == "Docker Engine - Community refused: port is already allocated"
    )
    assert logged(c) == []


def test_jigs_own_container_is_refused_what_would_stop_it(tmp_path, docker):
    c = client(tmp_path)
    base = "/api/containers/containers"
    for action in ("stop", "restart", "pause", "kill"):
        r = c.post(f"{base}/jig/{action}")
        assert r.status_code == 400, action
        assert r.json()["detail"] == f"jig is JIG's own container: JIG can't {action} it"
    r = c.post(f"{base}/{OWN[:12]}/rename", json={"name": "other"})
    assert r.json()["detail"] == "jig is JIG's own container: JIG can't rename it"
    r = c.delete(f"{base}/jig", params={"force": True})
    assert r.json()["detail"] == "jig is JIG's own container: JIG can't remove it"
    # Starting it is harmless: it's running.
    assert ok(c.post(f"{base}/jig/start"))["changed"] is False
    assert not any(
        s.startswith(f"POST /containers/{OWN}/") and "start" not in s for s in docker.seen
    )
    assert docker.containers[OWN]["State"] == "running"


def test_removing_with_volumes_needs_confirming(tmp_path, docker):
    c = client(tmp_path)
    r = c.delete("/api/containers/containers/db", params={"volumes": True})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "confirm"
    assert DB in docker.containers
    got = ok(c.delete("/api/containers/containers/db", params={"volumes": True, "confirm": True}))
    assert got == {"id": DB, "name": "db", "volumes": True}
    assert f"DELETE /containers/{DB}?force=false&v=true" in docker.seen
    ok(c.delete("/api/containers/containers/web", params={"force": True}))
    assert docker.containers.keys() == {OWN}
    assert logged(c) == ["Removed container db and its volumes", "Removed container web"]


def test_a_container_is_created_from_the_short_form(tmp_path, docker):
    c = client(tmp_path)
    form = {
        "image": "nginx:latest",
        "name": "shop",
        "ports": ["8081:80", "127.0.0.1:8443:443/tcp", "[::1]:53:53/udp", "9000"],
        "volumes": ["shopdata:/data", "/srv/shop:/usr/share/nginx/html:ro"],
        "environment": {"MODE": "live"},
        "restart": "unless-stopped",
        "start": True,
    }
    got = ok(c.post("/api/containers/containers", json=form))
    assert got["name"] == "shop" and got["started"] and got["warnings"] == []
    made = next(b for b in docker.bodies if "Image" in b)
    assert made["Env"] == ["MODE=live"]
    assert made["ExposedPorts"] == {"80/tcp": {}, "443/tcp": {}, "53/udp": {}, "9000/tcp": {}}
    assert made["HostConfig"]["PortBindings"]["443/tcp"] == [
        {"HostIp": "127.0.0.1", "HostPort": "8443"}
    ]
    assert made["HostConfig"]["PortBindings"]["53/udp"] == [{"HostIp": "::1", "HostPort": "53"}]
    assert made["HostConfig"]["PortBindings"]["9000/tcp"] == [{"HostIp": "", "HostPort": ""}]
    assert made["HostConfig"]["Binds"] == ["shopdata:/data", "/srv/shop:/usr/share/nginx/html:ro"]
    assert made["HostConfig"]["RestartPolicy"] == {"Name": "unless-stopped"}
    assert docker.find("shop")["State"] == "running"
    assert logged(c) == ["Created container shop from nginx:latest", "Started container shop"]

    def refused(**changes):
        r = c.post("/api/containers/containers", json={**form, "start": False, **changes})
        assert r.status_code in (400, 404), r.text
        return r.json()["detail"]

    assert refused(name="web") == "There's already a container named web"
    assert refused(image="redis:7", name="") == (
        "There's no image redis:7 here: pull it first, with Pull Container Image"
    )
    assert "isn't a port to publish" in refused(ports=["80:x"])
    assert "isn't a port to publish" in refused(ports=["70000:80"])
    assert "isn't a volume to mount" in refused(volumes=["data"])
    assert "isn't a volume to mount" in refused(volumes=["data:relative"])
    assert "isn't a variable" in refused(environment=["NOEQUALS"])
    assert "isn't a variable's name" in refused(environment={"1BAD": "x"})
    assert "isn't a restart policy" in refused(restart="sometimes")


def test_stop_and_restart_take_a_timeout_of_at_most_ten_minutes(tmp_path, docker):
    c = client(tmp_path)
    for action in ("stop", "restart"):
        for timeout in (-1, 601):
            r = c.post(f"/api/containers/containers/web/{action}", json={"timeout": timeout})
            assert r.status_code == 422, (action, timeout)
    assert docker.containers[WEB]["State"] == "running"
    assert ok(c.post("/api/containers/containers/web/stop", json={"timeout": 600}))["changed"]


def test_a_created_container_whose_start_is_refused_is_kept_with_a_warning(tmp_path, docker):
    docker.fail_start.add("shop")
    with client(tmp_path) as c:
        form = {"image": "nginx:latest", "name": "shop", "start": True}
        got = ok(c.post("/api/containers/containers", json=form))
        assert got["name"] == "shop" and got["started"] is False
        said = "Created shop, but it couldn't be started: "
        assert got["warning"].startswith(said) and "port is already allocated" in got["warning"]
        assert got["warning_said"]["id"] == "Created {name}, but it couldn't be started: {why}"
        # Left made, never removed, and the log keeps the warning.
        assert docker.find("shop")["State"] == "created"
        warned = [e for e in state(c).log.entries if e.get("level") == "warning"]
        assert warned and warned[-1]["message"] == got["warning"]

        # The node outputs it, and Environment's values stay out of the run's records.
        docker.fail_start.add("spare")
        n = node("n", "system.create_container", values={"image": "nginx:latest"})
        n["values"].update({"name": "spare", "start": True, "e0": "hunter2-value"})
        n["items"] = {"environment": [{"id": "e0", "name": "TOKEN", "type": "string"}]}
        links = [link("n", o, "out", o) for o in ("container", "started", "warning")]
        socks = [sock("container", "string"), sock("started", "bool"), sock("warning", "string")]
        out = run(c, doc("cc", "Create", root([n], links, socks)))
        assert out["outputs"]["container"] == "spare" and out["outputs"]["started"] is False
        assert "couldn't be started" in out["outputs"]["warning"]
        made = [b for b in docker.bodies if b.get("Image")][-1]
        assert made["Env"] == ["TOKEN=hunter2-value"]
        assert "hunter2-value" not in json.dumps(list(state(c).log.entries))


def test_a_stack_is_started_and_stopped_skipping_jigs_own(tmp_path, docker):
    c = client(tmp_path)
    started = ok(c.post("/api/containers/stacks/site/start"))
    # web and jig run already.
    assert started == {"project": "site", "done": ["db"], "skipped": [], "failed": []}
    stopped = ok(c.post("/api/containers/stacks/site/stop"))
    assert stopped["done"] == ["db", "web"] and stopped["skipped"] == ["jig"]
    assert docker.containers[OWN]["State"] == "running"
    assert logged(c) == ["Started stack site: db", "Stopped stack site: db, web"]

    # One that fails doesn't stop the rest, and the stack's action says so.
    docker.fail_start.add("db")
    r = c.post("/api/containers/stacks/site/start")
    assert (
        r.status_code == 400
        and "db, Docker Engine - Community refused: port is already allocated" in r.text
    )
    assert docker.containers[WEB]["State"] == "running"
    r = c.post("/api/containers/stacks/nothing/start")
    assert r.status_code == 404 and r.json()["detail"] == "There's no stack nothing"


def test_the_nodes_act_through_the_same_operations(tmp_path, docker):
    with client(tmp_path) as c:
        got = one(c, "system.start_container", {"container": "db"}, "id")["outputs"]["r"]
        assert got == DB
        stopped = one(
            c, "system.stop_container", {"container": "db", "timeout": 0}, "changed", "bool"
        )
        assert stopped["outputs"]["r"] is True
        renamed = one(c, "system.rename_container", {"container": "db", "name": "pg"}, "container")
        assert renamed["outputs"]["r"] == "pg"
        refused = one(c, "system.kill_container", {"container": "jig"}, "container")["outputs"]
        assert "JIG can't kill it" in refused["error"]
        stack = one(c, "system.stop_stack", {"project": "site"}, "skipped", "json")
        assert stack["outputs"]["r"] == ["jig"]
        names = one(c, "system.start_stack", {"project": "site"}, "containers", "json")
        assert names["outputs"]["r"] == ["pg", "web"]
        made = one(
            c,
            "system.create_container",
            {"image": "postgres:17", "name": "spare", "start": False},
            "container",
        )
        assert made["outputs"]["r"] == "spare" and docker.find("spare")["State"] == "created"
        # The node is the confirmation: With Volumes goes ahead.
        gone = one(
            c, "system.remove_container", {"container": "spare", "volumes": True}, "container"
        )
        assert gone["outputs"]["r"] == "spare" and docker.find("spare") is None
        run = logged(c)[0]
        assert run == "Started container db"
        by = [e for e in state(c).log.entries if "by" in e][0]["by"]
        assert by["kind"] == "run"


def test_every_action_is_a_side_effect():
    from jig import default_registry

    nodes = {n["id"]: n for n in default_registry().descriptor()["nodes"]}
    acting = [
        n
        for t, n in nodes.items()
        if t.startswith("system.")
        and any(w in t for w in ("container", "stack"))
        and not t.startswith(("system.list_", "system.inspect_"))
        and t not in ("system.container_status", "system.read_container_logs")
    ]
    assert len(acting) == 22
    assert all(n["side_effects"] for n in acting)
    assert {n["id"] for n in acting if n.get("slow")} == {
        "system.stop_container",
        "system.restart_container",
        "system.start_stack",
        "system.stop_stack",
        "system.pull_container_image",
        "system.run_in_container",
    }

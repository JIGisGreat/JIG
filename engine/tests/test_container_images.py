"""Images pulled, removed and pruned, networks and volumes made and removed, and a container
connected to a network (docs/editors/containers/managing.md#actions): a pull's progress announced as
a download's is and stopped, what can't be undone refused until it's confirmed, and what JIG's
own container uses never removed. Every request reaches the stand-in (`docker_api.py`)."""

from __future__ import annotations

import asyncio
from urllib.parse import parse_qsl, urlsplit

import pytest
from docker_api import DANGLING, OWN, POSTGRES, WEB, ok
from docker_api import stand_in as stand_in
from helpers import make_ops, state
from test_operations import client, one

from jig.operations import Invalid, container_images


def logged(c) -> list[str]:
    return [e["message"] for e in state(c).log.entries if "by" in e]


def test_a_pull_says_its_progress_as_a_download_does(tmp_path, docker, monkeypatch):
    monkeypatch.setattr(container_images, "PROGRESS_EVERY", 0)
    ops = make_ops(tmp_path)
    seen: list[dict] = []
    ops.listeners.add(seen.append)
    shown: list[dict] = []
    got = asyncio.run(ops.pull_container_image("redis", "7", shown.append))
    assert got == {"image": "redis:7", "id": "sha256:" + "7" * 64}
    assert "POST /images/create?fromImage=redis&tag=7" in docker.seen
    pulls = [e["pull"] for e in seen if e["what"] == "containers"]
    assert pulls[0] == {"image": "redis:7", "step": "download", "done": 0, "total": 0}
    # Bytes done of bytes known, the layer had already counting as its size: none.
    assert {"image": "redis:7", "step": "download", "done": 500, "total": 2000, "layers": 2} in (
        pulls
    )
    assert pulls[-1]["step"] == "done" and pulls[-1]["done"] == pulls[-1]["total"] == 2000
    assert any(p["step"] == "extract" for p in pulls)
    assert ops.container_image_pulls() == {"pulls": []}
    assert [e["message"] for e in ops.log.entries if "by" in e] == ["Pulled image redis:7"]

    # A name's own tag, or latest, never every tag.
    asyncio.run(ops.pull_container_image("ghcr.io/o/app:2"))
    assert "POST /images/create?fromImage=ghcr.io%2Fo%2Fapp&tag=2" in docker.seen
    asyncio.run(ops.pull_container_image("localhost:5000/app"))
    assert "POST /images/create?fromImage=localhost%3A5000%2Fapp&tag=latest" in docker.seen


def test_a_pull_that_fails_says_why(tmp_path, docker):
    ops = make_ops(tmp_path)
    seen: list[dict] = []
    ops.listeners.add(seen.append)
    with pytest.raises(Invalid, match="Couldn't pull private/app:latest: pull access denied"):
        asyncio.run(ops.pull_container_image("private/app"))
    docker.pull_lines = [*docker.pull_lines[:3], {"error": "unexpected EOF"}]
    with pytest.raises(Invalid, match="Couldn't pull redis:7: unexpected EOF"):
        asyncio.run(ops.pull_container_image("redis:7"))
    failed = [e["pull"] for e in seen if e.get("pull", {}).get("step") == "failed"]
    assert [p["error"] for p in failed][-1] == "Couldn't pull redis:7: unexpected EOF"
    with pytest.raises(Invalid, match="There's no image"):
        asyncio.run(ops.pull_container_image("../etc"))


def test_a_pull_is_stopped(tmp_path, docker):
    ops = make_ops(tmp_path)
    seen: list[dict] = []
    ops.listeners.add(seen.append)

    async def go():
        docker.pull_gate = asyncio.Event()
        status = ops.start_container_image_pull("redis:7")
        assert status["image"] == "redis:7"
        # Started again, it's the one going.
        assert ops.start_container_image_pull("redis", "7")["image"] == "redis:7"
        task = ops._pulls["redis:7"].task
        while ops._pulls["redis:7"].progress.get("done", 0) == 0:
            await asyncio.sleep(0.01)
        assert ops.container_image_pulls()["pulls"][0]["done"] == 500
        assert ops.stop_container_image_pull("redis:7") == {"image": "redis:7"}
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(go())
    # The stream closed, so Docker stops pulling too.
    assert docker.pull_closed and ops.container_image_pulls() == {"pulls": []}
    assert seen[-1]["pull"]["step"] == "stopped"
    with pytest.raises(Invalid, match="isn't being pulled"):
        ops.stop_container_image_pull("redis:7")


def test_pulls_through_the_api_and_the_node(tmp_path, docker):
    with client(tmp_path) as c:
        started = ok(c.post("/api/containers/pulls", json={"image": "redis", "tag": "7"}))
        assert started["image"] == "redis:7" and started["step"] == "download"
        r = c.post("/api/containers/pulls/nothing:1/stop")
        assert r.status_code == 400 and r.json()["detail"] == "nothing:1 isn't being pulled"
        got = one(c, "system.pull_container_image", {"image": "redis:7"}, "id")["outputs"]
        assert got["r"] == "sha256:" + "7" * 64
        failed = one(c, "system.pull_container_image", {"image": "private/app"}, "image")
        assert "pull access denied" in failed["outputs"]["error"]
    # Containers off: refused before it starts.
    off = client(tmp_path, {"JIG_HOST": "0.0.0.0"})
    r = off.post("/api/containers/pulls", json={"image": "redis"})
    assert r.status_code == 503 and "JIG_CONTAINERS=1" in r.json()["detail"]


def test_a_bad_tag_is_refused_with_its_message(tmp_path, docker):
    c = client(tmp_path)
    for image, tag, bad in (
        ("redis", "my tag", "my tag"),
        ("redis", "-x", "-x"),
        ("nginx:-x", "", "-x"),
    ):
        r = c.post("/api/containers/pulls", json={"image": image, "tag": tag})
        assert r.status_code == 400, bad
        assert r.json()["detail"] == f"{bad} isn't a tag an image can have"
        assert r.json()["message"]["id"] == "{name} isn't a tag an image can have"


def test_images_are_removed_and_pruned(tmp_path, docker):
    c = client(tmp_path)
    # One a stopped container uses: only with Force.
    r = c.delete("/api/containers/images/postgres:17")
    assert r.status_code == 400
    assert r.json()["detail"] == (
        "Image postgres:17 is used by a container: remove it first, or remove with Force"
    )
    gone = ok(c.delete("/api/containers/images/postgres:17", params={"force": True}))
    assert gone == {"image": "postgres:17", "untagged": ["postgres:17"], "deleted": [POSTGRES]}
    # JIG's own container's, whichever tag names it, even with Force.
    r = c.delete("/api/containers/images/nginx:1", params={"force": True})
    assert r.status_code == 400
    assert r.json()["detail"] == "JIG's own container uses image nginx:1, so JIG can't remove it"
    assert c.delete("/api/containers/images/redis:9").status_code == 404

    r = c.post("/api/containers/images/prune", json={})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "confirm"
    assert DANGLING in docker.images
    pruned = ok(c.post("/api/containers/images/prune", json={"confirm": True}))
    assert pruned == {"deleted": [DANGLING], "reclaimed": 99}
    assert sent(docker, "POST /images/prune") == {"filters": '{"dangling": ["true"]}'}
    assert logged(c) == ["Removed image postgres:17", "Pruned images: 1 deleted"]


def sent(docker, request: str) -> dict[str, str]:
    """The query of the last request that began `request`."""
    found = [s for s in docker.seen if s.startswith(request)][-1]
    return dict(parse_qsl(urlsplit(found.partition(" ")[2]).query))


def test_networks_are_made_removed_and_joined(tmp_path, docker):
    c = client(tmp_path)
    made = ok(c.post("/api/containers/networks", json={"name": "back"}))
    assert made == {"id": "m" * 64, "name": "back"}
    assert docker.bodies[-1] == {"Name": "back", "Driver": "bridge", "CheckDuplicate": True}
    r = c.post("/api/containers/networks", json={"name": "back"})
    assert r.json()["detail"] == "There's already a network named back"
    r = c.post("/api/containers/networks", json={"name": "x", "driver": "a b"})
    assert "isn't a driver" in r.json()["detail"]

    joined = ok(c.post("/api/containers/networks/back/connect", json={"container": "web"}))
    assert joined == {"network": "back", "container": "web", "id": WEB}
    assert docker.bodies[-1] == {"Container": WEB}
    ok(c.post("/api/containers/networks/back/disconnect", json={"container": "web"}))
    # JIG's own may join a network, never leave one.
    ok(c.post("/api/containers/networks/back/connect", json={"container": "jig"}))
    r = c.post("/api/containers/networks/site_default/disconnect", json={"container": "jig"})
    assert r.json()["detail"] == (
        "jig is JIG's own container: JIG can't disconnect it from a network"
    )

    r = c.delete("/api/containers/networks/site_default")
    assert r.json()["detail"] == (
        "JIG's own container uses network site_default, so JIG can't remove it"
    )
    r = c.delete("/api/containers/networks/host")
    assert r.status_code == 400 and "refused: host is a pre-defined network" in r.text
    assert ok(c.delete("/api/containers/networks/spare")) == {"name": "spare"}
    assert c.delete("/api/containers/networks/nothing").status_code == 404
    assert logged(c) == [
        "Created network back",
        "Connected container web to network back",
        "Disconnected container web from network back",
        "Connected container jig to network back",
        "Removed network spare",
    ]


def test_volumes_are_made_removed_and_pruned(tmp_path, docker):
    c = client(tmp_path)
    assert ok(c.post("/api/containers/volumes", json={"name": "cache"})) == {"name": "cache"}
    assert docker.bodies[-1] == {"Driver": "local", "Name": "cache"}
    # Named by Docker when it's given none.
    assert ok(c.post("/api/containers/volumes", json={}))["name"] == "f" * 64
    r = c.post("/api/containers/volumes", json={"name": "cache"})
    assert r.json()["detail"] == "There's already a volume named cache"

    r = c.delete("/api/containers/volumes/cache")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "confirm"
    assert "cache" in docker.volumes
    assert ok(c.delete("/api/containers/volumes/cache", params={"confirm": True}))
    r = c.delete("/api/containers/volumes/pgdata", params={"confirm": True})
    assert r.json()["detail"] == "Volume pgdata is used by a container: remove the container first"
    r = c.delete("/api/containers/volumes/jigdata", params={"confirm": True})
    assert r.json()["detail"] == "JIG's own container uses volume jigdata, so JIG can't remove it"

    r = c.post("/api/containers/volumes/prune", json={"every": True})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "confirm"
    pruned = ok(c.post("/api/containers/volumes/prune", json={"confirm": True}))
    assert pruned == {"deleted": ["anonymous1"], "reclaimed": 7}
    assert sent(docker, "POST /volumes/prune") == {}
    ok(c.post("/api/containers/volumes/prune", json={"confirm": True, "every": True}))
    assert sent(docker, "POST /volumes/prune") == {"filters": '{"all": ["true"]}'}
    assert logged(c)[-2:] == ["Pruned volumes: 1 deleted", "Pruned volumes: 0 deleted"]


def test_the_nodes_manage_through_the_same_operations(tmp_path, docker):
    with client(tmp_path) as c:
        suggested = ok(c.get("/api/suggest/container_images"))["items"]
        assert [x["value"] for x in suggested] == ["nginx:latest", "nginx:1", "postgres:17"]
        assert ok(c.get("/api/suggest/container_networks"))["items"]
        assert "pgdata" in [
            x["value"] for x in ok(c.get("/api/suggest/container_volumes"))["items"]
        ]
        net = one(c, "system.create_container_network", {"name": "back"}, "network")
        assert net["outputs"]["r"] == "back"
        joined = one(
            c,
            "system.connect_container_network",
            {"container": "web", "network": "back"},
            "container",
        )
        assert joined["outputs"]["r"] == "web"
        left = one(
            c,
            "system.disconnect_container_network",
            {"container": "web", "network": "back"},
            "network",
        )
        assert left["outputs"]["r"] == "back"
        gone = one(c, "system.remove_container_network", {"network": "back"}, "network")
        assert gone["outputs"]["r"] == "back"
        vol = one(c, "system.create_container_volume", {"name": "cache"}, "volume")
        assert vol["outputs"]["r"] == "cache"
        # The node is the confirmation the editor asks for.
        removed = one(c, "system.remove_container_volume", {"volume": "cache"}, "volume")
        assert removed["outputs"]["r"] == "cache" and "cache" not in docker.volumes
        pruned = one(c, "system.prune_container_volumes", {}, "deleted", "json")
        assert pruned["outputs"]["r"] == ["anonymous1"]
        images = one(c, "system.prune_container_images", {}, "reclaimed", "int")
        assert images["outputs"]["r"] == 99
        own = one(c, "system.remove_container_image", {"image": "nginx:latest"}, "image")
        assert "JIG's own container uses image" in own["outputs"]["error"]
        assert docker.containers[OWN]["State"] == "running"

"""Containers (docs/editors/containers/README.md): the socket found, Docker told from Podman and its
API version checked, each kind listed a page at a time and inspected, JIG's own container marked,
the loopback rule and each error, through the API and the nodes. Every request reaches a
stand-in Docker API, never a real socket (`conftest.no_docker`)."""

from __future__ import annotations

import httpx2
import pytest
from test_operations import client, one

from jig.containers import client as docker_client
from jig.containers import discovery, own

DOCKER_VERSION = {
    "Platform": {"Name": "Docker Engine - Community"},
    "Components": [{"Name": "Engine", "Version": "27.3.1"}],
    "Version": "27.3.1",
    "ApiVersion": "1.47",
    "MinAPIVersion": "1.24",
    "Os": "linux",
    "Arch": "amd64",
}
PODMAN_VERSION = {
    "Platform": {"Name": "linux/amd64/fedora-44"},
    "Components": [{"Name": "Podman Engine", "Version": "5.6.1"}],
    "Version": "5.6.1",
    "ApiVersion": "1.41",
    "Os": "linux",
    "Arch": "amd64",
}
OWN = "a" * 64
WEB = "b" * 64
DB = "c" * 64
NGINX = "sha256:" + "1" * 64
POSTGRES = "sha256:" + "2" * 64
UNUSED = "sha256:" + "3" * 64
NET = "n" * 12 + "0" * 52


def listed_container(cid, name, image, image_id, state, project="", ports=(), mounts=()):
    return {
        "Id": cid,
        "Names": [f"/{name}"],
        "Image": image,
        "ImageID": image_id,
        "Created": 1_700_000_000,
        "State": state,
        "Status": "Up 2 hours" if state == "running" else "Exited (0) 3 days ago",
        "Ports": list(ports),
        "Labels": {"com.docker.compose.project": project} if project else {},
        "NetworkSettings": {
            "Networks": {"web_default": {"NetworkID": NET, "IPAddress": "172.18.0.2"}}
            if state == "running"
            else {}
        },
        "Mounts": list(mounts),
    }


CONTAINERS = [
    listed_container(
        WEB,
        "web",
        "nginx:latest",
        NGINX,
        "running",
        project="site",
        ports=[
            {"IP": "0.0.0.0", "PrivatePort": 80, "PublicPort": 8080, "Type": "tcp"},
            {"IP": "::", "PrivatePort": 80, "PublicPort": 8080, "Type": "tcp"},
            {"PrivatePort": 443, "Type": "tcp"},
        ],
    ),
    listed_container(
        DB,
        "Database",
        "postgres:17",
        POSTGRES,
        "exited",
        project="site",
        mounts=[{"Type": "volume", "Name": "pgdata"}, {"Type": "bind", "Source": "/srv"}],
    ),
    listed_container(OWN, "jig", "jig", NGINX, "running"),
]
IMAGES = [
    {"Id": POSTGRES, "RepoTags": ["postgres:17"], "Size": 400, "Created": 1_690_000_000},
    {"Id": UNUSED, "RepoTags": ["<none>:<none>"], "Size": 10, "Created": 1_600_000_000},
    {"Id": NGINX, "RepoTags": ["nginx:latest", "nginx:1"], "Size": 190, "Created": 1_695_000_000},
]
NETWORKS = [
    {
        "Id": NET,
        "Name": "web_default",
        "Driver": "bridge",
        "Scope": "local",
        "Created": "2024-05-01T10:00:00.123456789Z",
    },
    {
        "Id": "h" * 64,
        "Name": "host",
        "Driver": "host",
        "Scope": "local",
        "Created": "2024-01-01T00:00:00Z",
    },
]
VOLUMES = {
    "Volumes": [
        {
            "Name": "pgdata",
            "Driver": "local",
            "Mountpoint": "/var/lib/docker/volumes/pgdata/_data",
            "CreatedAt": "2024-05-01T10:00:00+02:00",
            "Scope": "local",
            "Labels": {"com.docker.compose.project": "site"},
        },
        {
            "Name": "cache",
            "Driver": "local",
            "Mountpoint": "/var/lib/docker/volumes/cache/_data",
            "CreatedAt": "2024-02-01T00:00:00Z",
            "Scope": "local",
            "Labels": None,
        },
    ],
    "Warnings": None,
}
INSPECTED_WEB = {
    "Id": WEB,
    "Name": "/web",
    "Image": NGINX,
    "Created": "2024-05-01T10:00:00.5Z",
    "State": {"Status": "running", "Running": True},
    "Config": {
        "Image": "nginx:latest",
        "Labels": {"com.docker.compose.project": "site"},
        "Env": ["A=1"],
    },
    "NetworkSettings": {
        "Networks": {"web_default": {"NetworkID": NET, "IPAddress": "172.18.0.2"}},
        "Ports": {"80/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8080"}], "443/tcp": None},
    },
}


class StandIn:
    """Docker's Engine API, or Podman's, as much as JIG reads of it; every request kept."""

    def __init__(self, version: dict | None = None):
        self.version = version or DOCKER_VERSION
        self.seen: list[str] = []
        self.fail: Exception | None = None
        # What's at each place a socket may be, as `discovery.probe` finds it.
        self.places: dict[str, str] = {"/var/run/docker.sock": "ok"}

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if self.fail is not None:
            raise self.fail
        path = request.url.path
        self.seen.append(f"{path}?{request.url.query.decode()}" if request.url.query else path)
        found = {
            "/_ping": "OK",
            "/version": self.version,
            "/containers/json": CONTAINERS,
            "/images/json": IMAGES,
            "/networks": NETWORKS,
            "/volumes": VOLUMES,
            "/containers/web/json": INSPECTED_WEB,
            f"/images/{NGINX}/json": IMAGES[2],
            "/images/library/nginx:latest/json": IMAGES[2],
            "/networks/web_default": {**NETWORKS[0], "Containers": {WEB: {}}},
            "/volumes/pgdata": VOLUMES["Volumes"][0],
        }.get(path)
        if found is None:
            return httpx2.Response(404, json={"message": f"No such object: {path}"})
        if isinstance(found, str):
            return httpx2.Response(200, text=found)
        return httpx2.Response(200, json=found)


@pytest.fixture(name="docker")
def stand_in_docker(monkeypatch):
    """A socket at Docker's place, answered by the stand-in, with JIG in the container `OWN`."""
    api = StandIn()
    monkeypatch.setattr(discovery, "probe", lambda path: api.places.get(path, "missing"))
    monkeypatch.setattr(docker_client, "TRANSPORT", httpx2.MockTransport(api))
    monkeypatch.setattr(own, "hints", lambda: own.Hints(OWN, OWN[:12], True))
    return api


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def test_status_tells_docker_from_podman(tmp_path, docker):
    c = client(tmp_path)
    got = ok(c.get("/api/containers/status"))
    assert got["available"] and got["enabled"] and got["why"] is None
    assert (got["kind"], got["name"], got["version"]) == (
        "docker",
        "Docker Engine - Community",
        "27.3.1",
    )
    assert (got["socket"], got["source"], got["own"]) == ("/var/run/docker.sock", "docker", OWN)

    docker.version = PODMAN_VERSION
    docker.places["/var/run/docker.sock"] = "missing"
    docker.places["/run/podman/podman.sock"] = "ok"
    got = ok(c.get("/api/containers/status"))
    assert (got["kind"], got["api_version"], got["source"]) == ("podman", "1.41", "podman")


def test_containers_are_listed_a_page_at_a_time(tmp_path, docker):
    c = client(tmp_path)
    got = ok(c.get("/api/containers/containers"))
    assert got["total"] == 3 and got["offset"] == 0 and got["limit"] == 50
    assert [x["name"] for x in got["items"]] == ["Database", "jig", "web"]
    db, jig, web = got["items"]
    assert web["state"] == "running" and web["status"] == "Up 2 hours"
    assert web["image"] == "nginx:latest" and web["project"] == "site"
    assert web["created"] == "2023-11-14T22:13:20Z"
    assert web["ips"] == [{"network": "web_default", "ip": "172.18.0.2"}]
    # Published ports only, each once per address, in order.
    assert web["ports"] == [
        {"ip": "0.0.0.0", "public": 8080, "private": 80, "type": "tcp"},
        {"ip": "::", "public": 8080, "private": 80, "type": "tcp"},
    ]
    assert jig["own"] and not web["own"] and not db["own"]
    assert db["state"] == "exited" and db["ips"] == []
    # Every container, running or not.
    assert "/containers/json?all=true" in docker.seen

    page = ok(c.get("/api/containers/containers", params={"offset": 1, "limit": 1}))
    assert [x["name"] for x in page["items"]] == ["jig"] and page["total"] == 3
    past = ok(c.get("/api/containers/containers", params={"offset": 9, "limit": 9999}))
    assert past["items"] == [] and past["limit"] == 500


def test_images_networks_and_volumes_are_listed(tmp_path, docker):
    c = client(tmp_path)
    images = ok(c.get("/api/containers/images"))["items"]
    # By first tag, the untagged last.
    assert [x["tags"] for x in images] == [["nginx:latest", "nginx:1"], ["postgres:17"], []]
    assert [x["containers"] for x in images] == [2, 1, 0]
    assert images[2]["in_use"] is False and images[0]["size"] == 190
    assert images[0]["short_id"] == "1" * 12

    networks = ok(c.get("/api/containers/networks"))["items"]
    assert [x["name"] for x in networks] == ["host", "web_default"]
    assert networks[1]["containers"] == 2 and networks[1]["driver"] == "bridge"
    assert networks[1]["created"] == "2024-05-01T10:00:00Z"

    volumes = ok(c.get("/api/containers/volumes"))["items"]
    assert [x["name"] for x in volumes] == ["cache", "pgdata"]
    assert volumes[1]["in_use"] and volumes[1]["project"] == "site"
    assert volumes[1]["created"] == "2024-05-01T08:00:00Z" and not volumes[0]["in_use"]


def test_one_of_each_is_inspected(tmp_path, docker):
    c = client(tmp_path)
    web = ok(c.get("/api/containers/containers/web"))
    assert web["name"] == "web" and web["state"] == "running" and web["image"] == "nginx:latest"
    assert web["image_id"] == NGINX and web["project"] == "site"
    assert web["ports"] == [{"ip": "127.0.0.1", "public": 8080, "private": 80, "type": "tcp"}]
    assert web["inspect"]["Config"]["Env"] == ["A=1"] and not web["own"]

    image = ok(c.get("/api/containers/images/library/nginx:latest"))
    assert image["tags"] == ["nginx:latest", "nginx:1"] and image["containers"] == 2
    assert ok(c.get(f"/api/containers/images/{NGINX}"))["id"] == NGINX
    network = ok(c.get("/api/containers/networks/web_default"))
    assert network["containers"] == 1 and network["inspect"]["Containers"] == {WEB: {}}
    volume = ok(c.get("/api/containers/volumes/pgdata"))
    assert volume["in_use"] and volume["mountpoint"].endswith("/pgdata/_data")

    gone = c.get("/api/containers/containers/nothing")
    assert gone.status_code == 404 and gone.json()["detail"] == "There's no container nothing"
    assert gone.json()["message"] == {
        "id": "There's no container {name}",
        "values": {"name": "nothing"},
    }
    # A name that isn't one never reaches the API.
    before = len(docker.seen)
    assert c.get("/api/containers/images/../../containers/json").status_code == 404
    assert c.get("/api/containers/volumes/-rf").status_code == 404
    assert all("containers/json" in s or s in ("/_ping", "/version") for s in docker.seen[before:])


def test_each_error_is_said(tmp_path, docker):
    c = client(tmp_path)
    # No socket.
    docker.places.clear()
    r = c.get("/api/containers/containers")
    assert r.status_code == 503 and "No Docker or Podman socket" in r.json()["detail"]
    status = ok(c.get("/api/containers/status"))
    # JIG is in a container here, so it says to recreate it once the socket is mounted.
    assert not status["available"] and status["enabled"] and "--force-recreate" in status["why"]
    assert [p["found"] for p in status["tried"]] == ["missing", "missing"]

    # One JIG may not open.
    docker.places["/var/run/docker.sock"] = "denied"
    r = c.get("/api/containers/images")
    assert r.status_code == 503 and "can't open /var/run/docker.sock" in r.json()["detail"]
    assert r.json()["message"]["values"] == {"path": "/var/run/docker.sock"}

    # An engine that doesn't answer.
    docker.places["/var/run/docker.sock"] = "ok"
    docker.fail = httpx2.ConnectError("Connection refused")
    r = c.get("/api/containers/networks")
    assert r.status_code == 503 and "didn't answer" in r.json()["detail"]
    assert "Connection refused" in r.json()["detail"]
    docker.fail = None

    # An API too old.
    docker.version = {**DOCKER_VERSION, "ApiVersion": "1.40", "Version": "19.03.1"}
    r = c.get("/api/containers/volumes")
    assert r.status_code == 503 and "speaks API 1.40, and JIG needs 1.41" in r.json()["detail"]
    assert not ok(c.get("/api/containers/status"))["available"]


def test_containers_are_kept_to_this_machine(tmp_path, docker):
    c = client(tmp_path, {"JIG_HOST": "0.0.0.0"})
    status = ok(c.get("/api/containers/status"))
    assert not status["enabled"] and not status["available"] and status["tried"] == []
    assert "JIG_CONTAINERS=1" in status["why"]
    assert status["why_said"]["values"] == {"host": "0.0.0.0", "setting": "JIG_CONTAINERS"}
    r = c.get("/api/containers/containers")
    assert r.status_code == 503 and "JIG_CONTAINERS=1" in r.json()["detail"]
    assert docker.seen == []

    on = client(tmp_path, {"JIG_HOST": "0.0.0.0", "JIG_CONTAINERS": "1"})
    assert ok(on.get("/api/containers/status"))["available"]
    for host in ("127.0.0.1", "::1", "localhost"):
        assert ok(client(tmp_path, {"JIG_HOST": host}).get("/api/containers/status"))["enabled"]

    # Turned off, even on this machine, as scratch engines and the browser suite's are.
    docker.seen.clear()
    off = ok(client(tmp_path, {"JIG_CONTAINERS": "0"}).get("/api/containers/status"))
    assert not off["enabled"] and not off["available"] and "turned off" in off["why"]
    assert off["why_said"]["values"] == {"setting": "JIG_CONTAINERS", "value": "0"}
    assert docker.seen == []


def test_the_nodes_read_through_the_same_operations(tmp_path, docker):
    with client(tmp_path) as c:
        suggested = ok(c.get("/api/suggest/containers"))["items"]
        assert [x["value"] for x in suggested] == ["Database", "jig", "web"]
        status = one(c, "system.container_status", {}, "status", "json")["outputs"]["r"]
        assert status["kind"] == "docker" and status["own"] == OWN
        assert one(c, "system.container_status", {}, "available", "bool")["outputs"]["r"]
        names = one(c, "system.list_containers", {"offset": 1, "limit": 2}, "items", "json")
        assert [x["name"] for x in names["outputs"]["r"]] == ["jig", "web"]
        total = one(c, "system.list_container_volumes", {}, "total", "int")
        assert total["outputs"]["r"] == 2
        image = one(
            c, "system.inspect_container_image", {"image": "library/nginx:latest"}, "item", "json"
        )
        assert image["outputs"]["r"]["containers"] == 2
        network = one(
            c, "system.inspect_container_network", {"network": "web_default"}, "item", "json"
        )
        assert network["outputs"]["r"]["name"] == "web_default"
        volume = one(c, "system.inspect_container_volume", {"volume": "pgdata"}, "item", "json")
        assert volume["outputs"]["r"]["name"] == "pgdata"
        web = one(c, "system.inspect_container", {"container": "web"}, "item", "json")
        assert web["outputs"]["r"]["inspect"]["Id"] == WEB
        missing = one(c, "system.inspect_container", {"container": "nothing"}, "item", "json")
        assert "There's no container nothing" in missing["outputs"]["error"]

        docker.places.clear()
        off = one(c, "system.container_status", {}, "why", "string")["outputs"]["r"]
        assert "No Docker or Podman socket" in off
        failed = one(c, "system.list_containers", {}, "items", "json")["outputs"]
        assert "No Docker or Podman socket" in failed["error"]
        # A container input's suggestions say why there are none.
        assert "No Docker or Podman socket" in ok(c.get("/api/suggest/containers"))["error"]

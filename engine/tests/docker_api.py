"""A stand-in Docker Engine API that keeps what's changed
(docs/editors/containers/managing.md#actions): containers started, stopped and removed, images
pulled, networks and volumes made, as far as JIG manages them, and their output. Tests of managing
containers use it through `client.TRANSPORT`; nothing reaches a real socket
(`conftest.no_docker`)."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

import httpx2
import pytest
from docker_exec import Execs
from docker_logs import Logs

from jig.containers import client as docker_client
from jig.containers import discovery, own

VERSION = {
    "Platform": {"Name": "Docker Engine - Community"},
    "Components": [{"Name": "Engine", "Version": "27.3.1"}],
    "Version": "27.3.1",
    "ApiVersion": "1.47",
    "Os": "linux",
    "Arch": "amd64",
}
OWN = "a" * 64
WEB = "b" * 64
DB = "c" * 64
NGINX = "sha256:" + "1" * 64
POSTGRES = "sha256:" + "2" * 64
DANGLING = "sha256:" + "3" * 64

# A pull's lines, as Docker streams them: two layers, one had already.
PULL_LINES = [
    {"status": "Pulling from library/redis", "id": "7"},
    {"status": "Pulling fs layer", "id": "l1"},
    {"status": "Already exists", "id": "l2"},
    {"status": "Downloading", "progressDetail": {"current": 500, "total": 2000}, "id": "l1"},
    {"status": "Downloading", "progressDetail": {"current": 2000, "total": 2000}, "id": "l1"},
    {"status": "Download complete", "id": "l1"},
    {"status": "Extracting", "progressDetail": {"current": 10, "total": 2000}, "id": "l1"},
    {"status": "Pull complete", "id": "l1"},
    {"status": "Digest: sha256:" + "9" * 64},
    {"status": "Status: Downloaded newer image for redis:7"},
]


# Two readings of a container's stats: none yet (as before it's run a second), then 25% of one of
# its 4 CPUs' time and 300 MB used of 1 GB, 100 MB of it page cache.
STATS_IDLE = {"read": "0001-01-01T00:00:00Z", "cpu_stats": {}, "memory_stats": {}}
STATS_BUSY = {
    "read": "2026-11-27T10:00:01Z",
    "cpu_stats": {
        "cpu_usage": {"total_usage": 2_000_000_000},
        "system_cpu_usage": 20_000_000_000,
        "online_cpus": 4,
    },
    "precpu_stats": {
        "cpu_usage": {"total_usage": 1_000_000_000},
        "system_cpu_usage": 4_000_000_000,
    },
    "memory_stats": {
        "usage": 300_000_000,
        "limit": 1_000_000_000,
        "stats": {"inactive_file": 100_000_000},
    },
}


def event(kind: str, action: str, cid: str, name: str = "", **attributes: str) -> dict[str, Any]:
    """A line of Docker's event stream."""
    return {
        "Type": kind,
        "Action": action,
        "Actor": {"ID": cid, "Attributes": {"name": name, **attributes}},
        "time": 1_764_237_600,
    }


def container(cid: str, name: str, image: str, image_id: str, state: str, project: str = ""):
    return {
        "Id": cid,
        "Names": [f"/{name}"],
        "Image": image,
        "ImageID": image_id,
        "Created": 1_700_000_000,
        "State": state,
        "Status": state,
        "Labels": {"com.docker.compose.project": project} if project else {},
        "NetworkSettings": {"Networks": {"site_default": {"NetworkID": "n" * 64}}},
        "Mounts": [{"Type": "volume", "Name": "jigdata"}] if cid == OWN else [],
        "Ports": [],
    }


class Docker(Logs, Execs):
    """Docker's API as JIG manages containers through it; every request kept in `seen` as
    `METHOD /path?query`, and each body sent in `bodies`."""

    def __init__(self) -> None:
        self.containers: dict[str, dict[str, Any]] = {
            c["Id"]: c
            for c in (
                container(WEB, "web", "nginx:latest", NGINX, "running", "site"),
                container(DB, "db", "postgres:17", POSTGRES, "exited", "site"),
                container(OWN, "jig", "nginx:latest", NGINX, "running", "site"),
            )
        }
        self.images: dict[str, dict[str, Any]] = {
            NGINX: {"Id": NGINX, "RepoTags": ["nginx:latest", "nginx:1"]},
            POSTGRES: {"Id": POSTGRES, "RepoTags": ["postgres:17"]},
            DANGLING: {"Id": DANGLING, "RepoTags": []},
        }
        self.networks = {"site_default": "n" * 64, "spare": "s" * 64, "host": "h" * 64}
        self.volumes = {"jigdata", "pgdata", "anonymous1"}
        self.seen: list[str] = []
        self.bodies: list[Any] = []
        self.pull_lines: list[dict[str, Any]] = list(PULL_LINES)
        # A pull waits here once its first lines are sent, while set: a test then stops it.
        self.pull_gate: asyncio.Event | None = None
        self.pull_closed = False
        # Starting these fails as a port already taken does.
        self.fail_start: set[str] = set()
        # The event stream's lines, each streamed as it's put; None ends the stream, as the
        # daemon stopping does. `streams` counts the times it was opened.
        self.events: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        self.streams = 0
        # A container's stats, each read as Docker streams them about once a second.
        self.stats_docs: list[dict[str, Any]] = [STATS_IDLE, STATS_BUSY]
        self.stats_open: set[str] = set()
        Logs.__init__(self)
        Execs.__init__(self)

    def find(self, name: str) -> dict[str, Any] | None:
        for c in self.containers.values():
            if name in (c["Id"], c["Names"][0].lstrip("/")) or (
                len(name) >= 4 and c["Id"].startswith(name)
            ):
                return c
        return None

    def end_logs(self, cid: str) -> None:
        """A container stopping ends its output's streams and what runs in it."""
        Logs.end_logs(self, cid)
        self.end_execs(cid)

    def image(self, name: str) -> dict[str, Any] | None:
        name = name.removeprefix("library/")
        return next(
            (i for i in self.images.values() if name == i["Id"] or name in i["RepoTags"]), None
        )

    def listed(self, path: str) -> Any:
        if path == "/images/json":
            return [{**i, "Size": 1, "Created": 1} for i in self.images.values()]
        if path == "/networks":
            return [{"Id": i, "Name": n, "Driver": "bridge"} for n, i in self.networks.items()]
        return {"Volumes": [{"Name": v, "Driver": "local"} for v in sorted(self.volumes)]}

    async def __call__(self, request: httpx2.Request) -> httpx2.Response:
        path, method = request.url.path, request.method
        query = {k: v for k, v in request.url.params.items()}
        self.seen.append(f"{method} {path}" + (f"?{request.url.query.decode()}" if query else ""))
        body = json.loads(request.content) if request.content else None
        if body is not None:
            self.bodies.append(body)
        if path == "/_ping":
            return httpx2.Response(200, text="OK")
        if path == "/version":
            return httpx2.Response(200, json=VERSION)
        if method == "GET" and path == "/events":
            return self._events()
        if m := re.fullmatch(r"/containers/([^/]+)/stats", path):
            return self._stats(m[1])
        if m := re.fullmatch(r"/containers/([^/]+)/logs", path):
            return self._logs(m[1], query)
        if (execs := self.exec_request(method, path, query, body)) is not None:
            return execs
        if method == "GET" and path == "/containers/json":
            return httpx2.Response(200, json=list(self.containers.values()))
        if method == "GET" and path in ("/images/json", "/networks", "/volumes"):
            return httpx2.Response(200, json=self.listed(path))
        if m := re.fullmatch(r"/containers/([^/]+)(?:/(\w+))?", path):
            return self._container(method, m[1], m[2] or "", query, body)
        if path == "/images/create":
            return await self._pull(query)
        if method == "POST" and path == "/images/prune":
            gone = [i for i in self.images if not self.images[i]["RepoTags"]]
            for i in gone:
                del self.images[i]
            deleted = [{"Deleted": i} for i in gone]
            return httpx2.Response(200, json={"ImagesDeleted": deleted, "SpaceReclaimed": 99})
        if m := re.fullmatch(r"/images/(.+?)(/json)?", path):
            return self._image(method, m[1], bool(m[2]), query)
        if m := re.fullmatch(r"/networks(?:/([^/]+))?(?:/(\w+))?", path):
            return self._network(method, m[1] or "", m[2] or "", body)
        if m := re.fullmatch(r"/volumes(?:/([^/]+))?", path):
            return self._volume(method, m[1] or "", query, body)
        return missing(path)

    def _container(self, method, name, action, query, body) -> httpx2.Response:
        if name == "create" and method == "POST":
            image = self.image(body["Image"])
            if image is None:
                return missing(f"No such image: {body['Image']}")
            wanted = query.get("name") or "made"
            if self.find(wanted):
                return conflict(f'The container name "/{wanted}" is already in use')
            cid = "d" * 64
            self.containers[cid] = container(cid, wanted, body["Image"], image["Id"], "created")
            return httpx2.Response(201, json={"Id": cid, "Warnings": []})
        c = self.find(name)
        if c is None:
            return missing(f"No such container: {name}")
        state, shown = c["State"], c["Names"][0].lstrip("/")
        if method == "GET" and action == "json":
            tty = {"Tty": c["Id"] in self.tty}
            return httpx2.Response(
                200, json={**c, "Name": c["Names"][0], "Names": None, "Config": tty}
            )
        if method == "DELETE":
            if state == "running" and query.get("force") != "true":
                return conflict(f"cannot remove container {shown}: container is running")
            del self.containers[c["Id"]]
            self.end_logs(c["Id"])
            return httpx2.Response(204)
        if action == "start":
            if state == "running":
                return httpx2.Response(304)
            if shown in self.fail_start:
                return httpx2.Response(500, json={"message": "port is already allocated"})
            c["State"] = "running"
        elif action == "stop":
            if state != "running":
                return httpx2.Response(304)
            c["State"] = "exited"
            self.end_logs(c["Id"])
        elif action == "restart":
            self.end_logs(c["Id"])
            c["State"] = "running"
        elif action in ("pause", "kill"):
            if state != "running":
                return conflict(f"Container {c['Id']} is not running")
            c["State"] = "paused" if action == "pause" else "exited"
        elif action == "unpause":
            if state != "paused":
                return conflict(f"Container {c['Id']} is not paused")
            c["State"] = "running"
        elif action == "rename":
            if self.find(query["name"]):
                return conflict("name is already in use")
            c["Names"] = [f"/{query['name']}"]
        return httpx2.Response(204)

    def _events(self) -> httpx2.Response:
        self.streams += 1

        async def lines():
            while (line := await self.events.get()) is not None:
                yield (json.dumps(line) + "\n").encode()

        return httpx2.Response(200, content=lines())

    def _stats(self, name) -> httpx2.Response:
        c = self.find(name)
        if c is None:
            return missing(f"No such container: {name}")

        async def lines():
            self.stats_open.add(c["Id"])
            try:
                for doc in self.stats_docs:
                    yield (json.dumps(doc) + "\n").encode()
                # Then nothing new, as a container that's idle, until the stream is closed.
                await asyncio.Event().wait()
            finally:
                self.stats_open.discard(c["Id"])

        return httpx2.Response(200, content=lines())

    async def _pull(self, query) -> httpx2.Response:
        image = query["fromImage"]
        if image == "private/app":
            return missing("pull access denied for private/app, repository does not exist")

        async def lines():
            try:
                for i, line in enumerate(self.pull_lines):
                    yield (json.dumps(line) + "\n").encode()
                    if i == 3 and self.pull_gate is not None:
                        await self.pull_gate.wait()
                tag = f"{image}:{query.get('tag')}"
                self.images["sha256:" + "7" * 64] = {"Id": "sha256:" + "7" * 64, "RepoTags": [tag]}
            finally:
                self.pull_closed = True

        return httpx2.Response(200, content=lines())

    def _image(self, method, name, inspect, query) -> httpx2.Response:
        image = self.image(name)
        if image is None:
            return missing(f"No such image: {name}")
        if inspect:
            return httpx2.Response(200, json=image)
        users = [c for c in self.containers.values() if c["ImageID"] == image["Id"]]
        if users and query.get("force") != "true":
            return conflict(f"conflict: unable to remove {name}: image is being used")
        tag = name.removeprefix("library/")
        if tag in image["RepoTags"]:
            image["RepoTags"].remove(tag)
        out = [{"Untagged": tag}]
        if not image["RepoTags"]:
            del self.images[image["Id"]]
            out.append({"Deleted": image["Id"]})
        return httpx2.Response(200, json=out)

    def _network(self, method, name, action, body) -> httpx2.Response:
        if method == "POST" and name == "create":
            if body["Name"] in self.networks:
                return conflict(f"network with name {body['Name']} already exists")
            self.networks[body["Name"]] = "m" * 64
            return httpx2.Response(201, json={"Id": "m" * 64, "Warning": ""})
        if name not in self.networks:
            return missing(f"network {name} not found")
        if method == "DELETE":
            if name == "host":
                return httpx2.Response(403, json={"message": "host is a pre-defined network"})
            del self.networks[name]
            return httpx2.Response(204)
        return httpx2.Response(200)

    def _volume(self, method, name, query, body) -> httpx2.Response:
        if method == "POST" and name == "create":
            made = body.get("Name") or "f" * 64
            if made in self.volumes:
                return conflict(f"volume {made} already exists")
            self.volumes.add(made)
            return httpx2.Response(201, json={"Name": made, "Driver": body["Driver"]})
        if method == "POST" and name == "prune":
            gone = sorted(v for v in self.volumes if v == "anonymous1")
            self.volumes -= set(gone)
            return httpx2.Response(200, json={"VolumesDeleted": gone, "SpaceReclaimed": 7})
        if name not in self.volumes:
            return missing(f"get {name}: no such volume")
        if method == "DELETE":
            if name == "pgdata":
                return conflict("remove pgdata: volume is in use")
            self.volumes.remove(name)
            return httpx2.Response(204)
        return httpx2.Response(200, json={"Name": name})


def missing(why: str) -> httpx2.Response:
    return httpx2.Response(404, json={"message": why})


def conflict(why: str) -> httpx2.Response:
    return httpx2.Response(409, json={"message": why})


@pytest.fixture(name="docker")
def stand_in(monkeypatch) -> Docker:
    """A socket at Docker's place, answered by the stand-in, with JIG in the container `OWN`."""
    api = Docker()
    monkeypatch.setattr(discovery, "probe", lambda path: "ok" if "docker" in path else "missing")
    monkeypatch.setattr(docker_client, "TRANSPORT", httpx2.MockTransport(api))
    monkeypatch.setattr(own, "hints", lambda: own.Hints(OWN, OWN[:12], True))
    return api


def ok(r: Any) -> Any:
    assert r.status_code == 200, r.text
    return r.json()

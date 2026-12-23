"""Containers' socket found in order, JIG's own container known from its mounts, cgroup or host
name, and Docker's dates read (docs/editors/containers/README.md): no socket and no /proc reached,
the places and the files given by each test."""

from __future__ import annotations

import pytest
from test_containers import DB, OWN, WEB

from jig.containers import client as docker_client
from jig.containers import discovery, own
from jig.containers.listing import when


def test_the_socket_is_found_in_order(monkeypatch):
    environ = {"DOCKER_HOST": "unix:///custom/docker.sock", "XDG_RUNTIME_DIR": "/run/user/1000"}
    assert [(c.path, c.source) for c in discovery.candidates(environ)] == [
        ("/custom/docker.sock", "DOCKER_HOST"),
        ("/var/run/docker.sock", "docker"),
        ("/run/user/1000/podman/podman.sock", "podman_rootless"),
        ("/run/podman/podman.sock", "podman"),
    ]
    found = {"/run/user/1000/podman/podman.sock": "ok", "/run/podman/podman.sock": "ok"}
    monkeypatch.setattr(discovery, "probe", lambda path: found.get(path, "missing"))
    socket = discovery.find(environ)
    assert (socket.path, socket.source) == ("/run/user/1000/podman/podman.sock", "podman_rootless")
    assert [p["found"] for p in socket.tried] == ["missing", "missing", "ok", "ok"]

    # DOCKER_HOST over TCP or SSH isn't reached: said so, and the rest are tried.
    tried = discovery.tried({"DOCKER_HOST": "tcp://10.0.0.2:2375"})
    assert tried[0] == {
        "path": "tcp://10.0.0.2:2375",
        "source": "DOCKER_HOST",
        "found": "unsupported",
    }
    assert [p["source"] for p in tried[1:]] == ["docker", "podman"]

    # One JIG may not open is named; none at all says how to give one.
    found = {"/var/run/docker.sock": "denied"}
    with pytest.raises(docker_client.Unreachable, match="can't open /var/run/docker.sock"):
        discovery.find({})
    found = {}
    with pytest.raises(docker_client.Unreachable, match="No Docker or Podman socket"):
        discovery.find({})
    # In a container, it says to recreate it, as a restart keeps the old one without the mount.
    monkeypatch.setattr(own, "hints", lambda: own.Hints(None, "abc", True))
    with pytest.raises(docker_client.Unreachable, match="--force-recreate"):
        discovery.find({})


def test_jigs_own_container_is_known():
    mounts = (
        "1 0 0:1 / / rw - overlay overlay rw\n"
        f"2 1 0:2 /var/lib/docker/containers/{OWN}/hostname /etc/hostname rw - ext4 /dev/x rw\n"
    )
    assert own._from_mounts(mounts) == OWN
    # The host's own mounts name containers' folders, but never at these places.
    host = f"3 1 0:3 / /var/lib/docker/containers/{WEB}/mounts/shm rw - tmpfs shm rw\n"
    assert own._from_mounts(host) is None
    podman = (
        "4 1 0:4 /home/u/.local/share/containers/storage/overlay-containers/"
        f"{DB}/userdata/hosts /etc/hosts rw - x y rw\n"
    )
    assert own._from_mounts(podman) == DB
    assert own._from_cgroup(f"0::/system.slice/docker-{WEB}.scope\n") == WEB
    assert own._from_cgroup("0::/user.slice/user-1000.slice\n") is None

    ids = [OWN, WEB, DB]
    assert own.own_id(ids, own.Hints(WEB, "x", True)) == WEB
    # Inside a container, its host name, Docker's first twelve digits, when only one matches.
    assert own.own_id(ids, own.Hints(None, OWN[:12], True)) == OWN
    assert own.own_id(ids, own.Hints(None, OWN[:12], False)) is None
    assert own.own_id(ids, own.Hints(None, "laptop", True)) is None


def test_dates_are_read_as_docker_gives_them():
    assert when(1_700_000_000) == "2023-11-14T22:13:20Z"
    assert when("2024-05-01T10:00:00.123456789Z") == "2024-05-01T10:00:00Z"
    assert when("0001-01-01T00:00:00Z") is None and when(0) is None and when(None) is None
    assert when("soon") == "soon"

"""Containers, images, networks and volumes as JIG lists them
(docs/editors/containers/managing.md#whats-listed): each a few fields from Docker's own document,
the same from a listing as from an inspect, and a page of them. The API doesn't page, so JIG sorts
each kind steadily and cuts the page itself."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any

PROJECT = "com.docker.compose.project"
SERVICE = "com.docker.compose.service"
PAGE = 50
MOST = 500

_FRACTION = re.compile(r"(\.\d{6})\d+")


def when(value: Any) -> str | None:
    """A date as Docker gives it, Unix seconds or RFC 3339 with nanoseconds, in UTC to the
    second; None for none (Docker's zero date too)."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        if value <= 0:
            return None
        at = datetime.fromtimestamp(value, UTC)
    elif isinstance(value, str) and value and not value.startswith("0001-"):
        try:
            at = datetime.fromisoformat(_FRACTION.sub(r"\1", value).replace("Z", "+00:00"))
        except ValueError:
            return value
        if at.tzinfo is None:
            at = at.replace(tzinfo=UTC)
    else:
        return None
    return at.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def page(items: list[dict[str, Any]], offset: int = 0, limit: int = PAGE) -> dict[str, Any]:
    """`limit` items from `offset` (at most `MOST`), with how many there are."""
    offset = max(0, int(offset))
    limit = min(max(1, int(limit)), MOST)
    return {
        "items": items[offset : offset + limit],
        "total": len(items),
        "offset": offset,
        "limit": limit,
    }


def _labels(doc: Mapping[str, Any]) -> dict[str, str]:
    return dict(doc.get("Labels") or (doc.get("Config") or {}).get("Labels") or {})


def _networks(doc: Mapping[str, Any]) -> dict[str, Any]:
    return dict((doc.get("NetworkSettings") or {}).get("Networks") or {})


def _ports(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Published ports, from a listing's `Ports` or an inspect's `NetworkSettings.Ports`."""
    found: set[tuple[str, int, int, str]] = set()
    for p in doc.get("Ports") or []:
        if isinstance(p, dict) and p.get("PublicPort"):
            found.add(
                (str(p.get("IP") or ""), int(p["PublicPort"]), int(p["PrivatePort"]), p["Type"])
            )
    inspected = (doc.get("NetworkSettings") or {}).get("Ports") or {}
    if isinstance(inspected, dict):
        for key, bound in inspected.items():
            private, _, proto = str(key).partition("/")
            for b in bound or []:
                if b.get("HostPort"):
                    found.add(
                        (b.get("HostIp") or "", int(b["HostPort"]), int(private), proto or "tcp")
                    )
    return [
        {"ip": ip, "public": public, "private": private, "type": proto}
        for ip, public, private, proto in sorted(found, key=lambda x: (x[1], x[3], x[0]))
    ]


def container(doc: Mapping[str, Any], own: str | None = None) -> dict[str, Any]:
    """A container, from `/containers/json` or `/containers/{id}/json`."""
    cid = str(doc.get("Id") or "")
    names = doc.get("Names") or ([doc["Name"]] if doc.get("Name") else [])
    state = doc.get("State")
    if isinstance(state, dict):  # inspect's
        status = str(state.get("Status") or "")
        state, shown = status, status
    else:
        state, shown = str(state or ""), str(doc.get("Status") or "")
    labels = _labels(doc)
    config = doc.get("Config") or {}
    return {
        "id": cid,
        "short_id": cid[:12],
        "name": str(names[0]).lstrip("/") if names else cid[:12],
        "state": state,
        "status": shown,
        "image": str(config.get("Image") or doc.get("Image") or ""),
        "image_id": str(doc.get("ImageID") or (doc.get("Image") if config else "") or ""),
        "created": when(doc.get("Created")),
        "ips": [
            {"network": n, "ip": v.get("IPAddress")}
            for n, v in sorted(_networks(doc).items())
            if isinstance(v, dict) and v.get("IPAddress")
        ],
        "ports": _ports(doc),
        "project": labels.get(PROJECT, ""),
        "service": labels.get(SERVICE, ""),
        "own": bool(own) and cid == own,
    }


def image(doc: Mapping[str, Any], used: Mapping[str, int]) -> dict[str, Any]:
    """An image, from `/images/json` or `/images/{name}/json`; `used` counts the containers
    using each image id."""
    iid = str(doc.get("Id") or "")
    tags = [t for t in doc.get("RepoTags") or [] if t and t != "<none>:<none>"]
    return {
        "id": iid,
        "short_id": iid.removeprefix("sha256:")[:12],
        "tags": tags,
        "size": int(doc.get("Size") or 0),
        "created": when(doc.get("Created")),
        "containers": used.get(iid, 0),
        "in_use": used.get(iid, 0) > 0,
    }


def network(doc: Mapping[str, Any], used: Mapping[str, int]) -> dict[str, Any]:
    """A network, from `/networks` or `/networks/{id}`; `used` counts containers by network id."""
    nid = str(doc.get("Id") or doc.get("ID") or "")
    attached = doc.get("Containers")
    count = len(attached) if isinstance(attached, dict) and attached else used.get(nid, 0)
    return {
        "id": nid,
        "short_id": nid[:12],
        "name": str(doc.get("Name") or ""),
        "driver": str(doc.get("Driver") or ""),
        "scope": str(doc.get("Scope") or ""),
        "internal": bool(doc.get("Internal")),
        "created": when(doc.get("Created")),
        "containers": count,
    }


def volume(doc: Mapping[str, Any], used: Mapping[str, int]) -> dict[str, Any]:
    """A volume, from `/volumes` or `/volumes/{name}`; `used` counts containers by volume name."""
    name = str(doc.get("Name") or "")
    return {
        "name": name,
        "driver": str(doc.get("Driver") or ""),
        "mountpoint": str(doc.get("Mountpoint") or ""),
        "scope": str(doc.get("Scope") or ""),
        "created": when(doc.get("CreatedAt")),
        "project": _labels(doc).get(PROJECT, ""),
        "containers": used.get(name, 0),
        "in_use": used.get(name, 0) > 0,
    }


def uses(containers: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    """From a listing of every container: how many use each image id, each network id and each
    volume name."""
    images: dict[str, int] = {}
    networks: dict[str, int] = {}
    volumes: dict[str, int] = {}
    for c in containers:
        if iid := c.get("ImageID"):
            images[iid] = images.get(iid, 0) + 1
        for v in _networks(c).values():
            if isinstance(v, dict) and (nid := v.get("NetworkID")):
                networks[nid] = networks.get(nid, 0) + 1
        for m in c.get("Mounts") or []:
            if m.get("Type") == "volume" and (name := m.get("Name")):
                volumes[name] = volumes.get(name, 0) + 1
    return {"images": images, "networks": networks, "volumes": volumes}


def by_name(item: Mapping[str, Any]) -> tuple[str, str]:
    """The steady order: by name (an image by its first tag, untagged last), then id."""
    if "tags" in item:
        first = item["tags"][0].lower() if item["tags"] else "￿"
        return first, item["id"]
    return str(item.get("name", "")).lower(), str(item.get("id", ""))

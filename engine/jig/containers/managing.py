"""Images, networks and volumes managed (docs/editors/containers/managing.md#actions) over an open
`Api`: removed, pruned, made, and a container connected to a network or disconnected. What JIG's own
container uses is never removed from JIG, nor is it cut off its network."""

from __future__ import annotations

import json
import re
from typing import Any

from ..messages import Message, msg
from . import acting, own
from .client import Api, checked
from .errors import Refused

# By kind, a sentence each, as translated.
OWN_USES = {
    "image": msg("JIG's own container uses image {name}, so JIG can't remove it"),
    "network": msg("JIG's own container uses network {name}, so JIG can't remove it"),
    "volume": msg("JIG's own container uses volume {name}, so JIG can't remove it"),
}
IMAGE_IN_USE = msg("Image {name} is used by a container: remove it first, or remove with Force")
VOLUME_IN_USE = msg("Volume {name} is used by a container: remove the container first")
NETWORK_IN_USE = msg("Network {name} has containers on it: disconnect them first")
TAKEN = {
    "network": msg("There's already a network named {name}"),
    "volume": msg("There's already a volume named {name}"),
}
NOT_A_NAME = {
    "network": msg(
        "{name} isn't a network's name: letters, digits, _ . and -, starting with a letter or digit"
    ),
    "volume": msg(
        "{name} isn't a volume's name: letters, digits, _ . and -, starting with a letter or digit"
    ),
}

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_DRIVER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]*$")


async def own_uses(api: Api) -> dict[str, set[str]]:
    """The image id, volume names and network ids and names JIG's own container uses; none when
    JIG isn't in one."""
    listed = await api.get("/containers/json", {"all": "true"}) or []
    mine = own.own_id((str(c.get("Id") or "") for c in listed), own.hints())
    out: dict[str, set[str]] = {"images": set(), "volumes": set(), "networks": set()}
    for c in listed:
        if mine and c.get("Id") == mine:
            out["images"].add(str(c.get("ImageID") or ""))
            out["volumes"] |= {
                str(m.get("Name")) for m in c.get("Mounts") or [] if m.get("Type") == "volume"
            }
            for name, n in ((c.get("NetworkSettings") or {}).get("Networks") or {}).items():
                out["networks"] |= {name, str((n or {}).get("NetworkID") or "")}
    return out


def new_name(name: str, what: str) -> str:
    name = name.strip()
    if not _NAME.match(name):
        raise Refused(Message(NOT_A_NAME[what], name=repr(name)))
    return name


def driver(given: str, default: str) -> str:
    given = given.strip() or default
    if not _DRIVER.match(given):
        raise Refused(Message("{driver} isn't a driver", driver=repr(given)))
    return given


def _prune_filters(**filters: str) -> dict[str, str]:
    return {"filters": json.dumps({k: [v] for k, v in filters.items()})} if filters else {}


# ── Images ───────────────────────────────────────────────────────────────────


async def remove_image(api: Api, name: str, force: bool) -> dict[str, Any]:
    """An image's tag removed, and the image with it when it was its last: what was untagged and
    deleted. Refused for the image JIG's own container runs."""
    doc = await api.get(f"/images/{checked(name, 'image')}/json", what="image", name=name)
    if str(doc.get("Id") or "") in (await own_uses(api))["images"]:
        raise Refused(Message(OWN_USES["image"], name=name))
    _, got = await api.send(
        "DELETE",
        f"/images/{checked(name, 'image')}",
        {"force": str(force).lower()},
        what="image",
        name=name,
        conflict=Message(IMAGE_IN_USE, name=name),
    )
    items = got or []
    return {
        "image": name,
        "untagged": [str(i["Untagged"]) for i in items if i.get("Untagged")],
        "deleted": [str(i["Deleted"]) for i in items if i.get("Deleted")],
    }


async def prune_images(api: Api) -> dict[str, Any]:
    """Every dangling image (untagged, used by no container) deleted, and the bytes freed."""
    _, got = await api.send("POST", "/images/prune", _prune_filters(dangling="true"))
    got = got or {}
    deleted = [str(i.get("Deleted")) for i in got.get("ImagesDeleted") or [] if i.get("Deleted")]
    return {"deleted": deleted, "reclaimed": int(got.get("SpaceReclaimed") or 0)}


# ── Networks ─────────────────────────────────────────────────────────────────


async def create_network(api: Api, name: str, given_driver: str = "") -> dict[str, Any]:
    name = new_name(name, "network")
    _, got = await api.send(
        "POST",
        "/networks/create",
        body={"Name": name, "Driver": driver(given_driver, "bridge"), "CheckDuplicate": True},
        conflict=Message(TAKEN["network"], name=name),
    )
    return {"id": str((got or {}).get("Id") or ""), "name": name}


async def remove_network(api: Api, name: str) -> dict[str, Any]:
    if name.strip() in (await own_uses(api))["networks"]:
        raise Refused(Message(OWN_USES["network"], name=name))
    await api.send(
        "DELETE",
        f"/networks/{checked(name, 'network')}",
        what="network",
        name=name,
        conflict=Message(NETWORK_IN_USE, name=name),
    )
    return {"name": name.strip()}


async def connect(api: Api, network: str, container: str, joined: bool) -> dict[str, Any]:
    """A container connected to a network, or disconnected from it (`joined` false), which is
    refused for JIG's own."""
    c = await acting.target(api, container, "" if joined else "disconnect")
    url = f"/networks/{checked(network, 'network')}/{'connect' if joined else 'disconnect'}"
    await api.send("POST", url, body={"Container": c["id"]}, what="network", name=network)
    return {"network": network.strip(), "container": c["name"], "id": c["id"]}


# ── Volumes ──────────────────────────────────────────────────────────────────


async def create_volume(api: Api, name: str = "", given_driver: str = "") -> dict[str, Any]:
    """A volume made: Docker names one given no name."""
    body: dict[str, Any] = {"Driver": driver(given_driver, "local")}
    if name.strip():
        body["Name"] = new_name(name, "volume")
    _, got = await api.send(
        "POST",
        "/volumes/create",
        body=body,
        conflict=Message(TAKEN["volume"], name=name.strip()),
    )
    return {"name": str((got or {}).get("Name") or name.strip())}


async def remove_volume(api: Api, name: str) -> dict[str, Any]:
    if name.strip() in (await own_uses(api))["volumes"]:
        raise Refused(Message(OWN_USES["volume"], name=name))
    await api.send(
        "DELETE",
        f"/volumes/{checked(name, 'volume')}",
        what="volume",
        name=name,
        conflict=Message(VOLUME_IN_USE, name=name),
    )
    return {"name": name.strip()}


async def prune_volumes(api: Api, every: bool) -> dict[str, Any]:
    """Every volume no container uses deleted: on Docker 23 and newer only anonymous ones,
    unless `every`. What went, and the bytes freed."""
    # Older engines prune every unused volume, and don't know the filter.
    filters = {"all": "true"} if every and api.version >= (1, 42) else {}
    _, got = await api.send("POST", "/volumes/prune", _prune_filters(**filters))
    got = got or {}
    return {
        "deleted": [str(v) for v in got.get("VolumesDeleted") or []],
        "reclaimed": int(got.get("SpaceReclaimed") or 0),
    }

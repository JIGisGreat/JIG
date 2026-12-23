"""Each kind read whole and sorted, and one of each inspected
(docs/editors/containers/managing.md#whats-listed), over an open `Api`. An inspect gives the fields
a listing does, and Docker's whole document as `inspect`."""

from __future__ import annotations

from typing import Any

from . import listing, own
from .client import Api, checked

KINDS = ("containers", "images", "networks", "volumes")


async def _all_containers(api: Api) -> list[dict[str, Any]]:
    found = await api.get("/containers/json", {"all": "true"})
    return [c for c in found or [] if isinstance(c, dict)]


async def containers(api: Api) -> tuple[list[dict[str, Any]], str | None]:
    """Every container, running or not, sorted, JIG's own marked; and its id."""
    found = await _all_containers(api)
    mine = own.own_id((str(c.get("Id") or "") for c in found), own.hints())
    items = [listing.container(c, mine) for c in found]
    return sorted(items, key=listing.by_name), mine


async def listed(api: Api, kind: str) -> list[dict[str, Any]]:
    """Every image, network or volume, sorted, with the containers using each counted."""
    used = listing.uses(await _all_containers(api))
    if kind == "images":
        found = await api.get("/images/json")
        items = [listing.image(d, used["images"]) for d in found or []]
    elif kind == "networks":
        found = await api.get("/networks")
        items = [listing.network(d, used["networks"]) for d in found or []]
    else:
        found = (await api.get("/volumes") or {}).get("Volumes") or []
        items = [listing.volume(d, used["volumes"]) for d in found]
    return sorted(items, key=listing.by_name)


async def inspected(api: Api, kind: str, name: str) -> dict[str, Any]:
    """One container, image, network or volume by its id or name, `Missing` when there's none."""
    if kind == "containers":
        doc = await api.get(
            f"/containers/{checked(name, 'container')}/json", what="container", name=name
        )
        mine = own.own_id([str(doc.get("Id") or "")], own.hints())
        return {**listing.container(doc, mine), "inspect": doc}
    if kind == "images":
        doc = await api.get(f"/images/{checked(name, 'image')}/json", what="image", name=name)
        used = listing.uses(await _all_containers(api))
        return {**listing.image(doc, used["images"]), "inspect": doc}
    if kind == "networks":
        doc = await api.get(f"/networks/{checked(name, 'network')}", what="network", name=name)
        used = listing.uses(await _all_containers(api))
        return {**listing.network(doc, used["networks"]), "inspect": doc}
    doc = await api.get(f"/volumes/{checked(name, 'volume')}", what="volume", name=name)
    used = listing.uses(await _all_containers(api))
    return {**listing.volume(doc, used["volumes"]), "inspect": doc}

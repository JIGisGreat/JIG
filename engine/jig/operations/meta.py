"""The metadata of what keeps its own catalogue and description: agents, dashboards, layouts and
saved workspaces (docs/library/assets.md#assets)."""

from __future__ import annotations

from typing import Any

from .. import agents, dashboards, layouts


def own_meta(
    a: agents.Agent | dashboards.Dashboard | layouts.Layout | dict[str, Any],
) -> dict[str, Any]:
    """The catalogue, description and asset metadata of something that keeps its own catalogue and
    description (an agent, a dashboard, a layout, or a saved workspace's document), flat as other
    assets list theirs, and whether it's an asset."""
    if isinstance(a, dict):
        asset, catalogue, description = a.get("asset"), a.get("catalogue"), a.get("description")
    else:
        asset = a.asset.model_dump(mode="json") if a.asset is not None else None
        catalogue, description = a.catalogue, a.description
    extra = dict(asset or {})
    for k in ("catalogue", "description"):
        extra.pop(k, None)
    return {
        "author": "",
        "licence": "",
        "copyright": "",
        "tags": [],
        "preview": "",
        **extra,
        "catalogue": catalogue,
        "description": description or "",
        "asset": asset is not None,
    }

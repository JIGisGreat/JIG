"""Move to New Workflow (docs/graph/groups.md#move-to-new-workflow): a local group, with the
local groups nested in it, made the root of a saved workflow of its own, and every instance of it
in the workflow it came from swapped for a linked one. Sockets keep their ids, so links stay.

Pure: the operation (`Operations.move_to_new_workflow`) checks, saves and records. Walks use
explicit stacks, as nesting depth is unlimited."""

from __future__ import annotations

from .document import Asset, Group, LinkRef, Workflow
from .library import is_linked, link_key


def nested(wf: Workflow, group_id: str) -> set[str]:
    """`group_id` and every group its instances reach, at any depth: local ones and link entries."""
    found = {group_id}
    stack = [group_id]
    while stack:
        for n in wf.groups[stack.pop()].nodes:
            if n.group and n.group not in found and n.group in wf.groups:
                found.add(n.group)
                stack.append(n.group)
    return found


def move_out(
    wf: Workflow, group_id: str, new_id: str, name: str, asset: Asset
) -> tuple[Workflow, Workflow]:
    """The new workflow, its root `group_id` named `name` and marked as an asset, and `wf` with
    its instances linking it. A nested group that stays in `wf`, used elsewhere there too, is
    copied, its copy no asset (the one left is), so the library doesn't offer it twice."""
    g = wf.groups[group_id]
    inside = nested(wf, group_id)
    key = link_key(new_id, group_id)
    entry = Group(name=name, interface=g.interface, link=LinkRef(workflow=new_id, group=group_id))
    swapped = {
        gid: grp.model_copy(
            update={
                "nodes": [
                    n.model_copy(update={"group": key}) if n.group == group_id else n
                    for n in grp.nodes
                ]
            }
        )
        for gid, grp in wf.groups.items()
        if gid != group_id
    }
    swapped[key] = entry
    left = wf.model_copy(update={"groups": swapped})
    kept = nested(left, left.root)
    left = left.model_copy(update={"groups": {k: v for k, v in swapped.items() if k in kept}})
    groups = {
        gid: (wf.groups[gid].model_copy(update={"asset": None}) if gid in kept else wf.groups[gid])
        for gid in inside
        if gid != group_id
    }
    groups[group_id] = g.model_copy(update={"name": name, "asset": asset})
    # A copy of `wf`'s document rather than a new one, which would be read as version 1.
    made = wf.model_copy(
        update={
            "id": new_id,
            "name": name,
            "root": group_id,
            "groups": groups,
            "locked": False,
            "catalogue": None,
        }
    )
    return made, left


def gone(before: Workflow, after: Workflow) -> set[str]:
    """The local groups `before` had that `after` doesn't: what links to them would lose."""
    return {k for k in before.groups if not is_linked(k) and k not in after.groups}

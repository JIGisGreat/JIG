"""Seeds that move each run: the Seed node's Each Run, and moving them before a node editor's run
(docs/nodes/math.md#seed)."""

from __future__ import annotations

import random
from dataclasses import replace

from .compiler import Plan
from .document import Workflow

TYPE = "input.seed"

# What a seed does each run, as ComfyUI's "control after generate", but before the run.
CONTROLS = [
    ("fixed", "Fixed"),
    ("increment", "Increment"),
    ("decrement", "Decrement"),
    ("random", "Random"),
]

# A random seed is a 32-bit one: what most models take, and shown as a number in the editor.
BIGGEST = 2**32 - 1


def fresh() -> int:
    return random.randint(0, BIGGEST)


def moved(control: str, seed: int) -> int:
    """The seed `control` gives a run after one that used `seed`."""
    if control == "increment":
        return seed + 1
    if control == "decrement":
        return max(seed - 1, 0)
    if control == "random":
        return fresh()
    return seed


def _definition(wf: Workflow, path: str) -> tuple[str, str] | None:
    """The group and node a plan's node comes from, unless it's in a linked group, which the run
    can't change."""
    *instances, node_id = path.split("/")
    group = wf.root
    for instance in instances:
        g = wf.groups.get(group)
        n = next((n for n in g.nodes if n.id == instance), None) if g else None
        if n is None or n.group is None:
            return None
        group = n.group
    g = wf.groups.get(group)
    return None if g is None or g.link is not None else (group, node_id)


def own_seeds(plan: Plan) -> Plan:
    """A copy of `plan` whose Seed nodes are its own to move, the rest shared, for another run
    of the same queueing. Its zones' bodies are copied too, innermost first, on a list rather
    than by recursion: a Seed in a group instance in a body is in the body."""
    plans = [plan]
    for p in plans:  # grows as it goes: every body, each after the plan it's in
        plans += [n.zone.body for n in p.nodes.values() if n.zone is not None]
    copies: dict[int, Plan] = {}
    for p in reversed(plans):
        nodes = {}
        for path, n in p.nodes.items():
            if n.spec.id == TYPE:
                n = replace(n, inputs=dict(n.inputs))
            elif n.zone is not None:
                n = replace(n, zone=replace(n.zone, body=copies[id(n.zone.body)]))
            nodes[path] = n
        copies[id(p)] = replace(p, nodes=nodes)
    return copies[id(plan)]


def move_seeds(
    wf: Workflow, plan: Plan, used: dict[tuple[str, str], int] | None = None
) -> list[dict]:
    """Move the seeds of the Seed nodes a node editor's run uses, before it runs
    (docs/nodes/math.md#seed): `plan` runs them as Fixed with their new seeds, which are
    returned for the editor to write back into `wf`, its document: `{group, node, input,
    value}`, the input named so the editor needn't know it. A node is moved once however many
    instances of its group run, a zone's body's too, and only while Each Run and Seed are values
    rather than links, in a group of the workflow's own. A locked workflow is left as it is.
    `used`, the seeds an earlier run of the same queueing used by group and node, is moved from
    instead of the document, and updated (docs/graph/execution/run-queue.md)."""
    out: dict[tuple[str, str], int] = {}
    used = {} if used is None else used
    if wf.locked:
        return []
    for flat in plan.every_node():
        control, seed = flat.inputs.get("control"), flat.inputs.get("seed")
        if flat.spec.id != TYPE or not control or not seed:
            continue
        if control.kind != "const" or seed.kind != "const" or control.value == "fixed":
            continue
        where = _definition(wf, flat.path)
        if where is None:
            continue
        if where not in out:
            out[where] = moved(control.value, used.get(where, int(seed.value or 0)))
        flat.inputs["control"] = replace(control, value="fixed")
        flat.inputs["seed"] = replace(seed, value=out[where])
    used.update(out)
    return [{"group": g, "node": n, "input": "seed", "value": v} for (g, n), v in out.items()]

"""Workflow nodes: the saved workflows, as the node editor's workflow browser shows them
(docs/architecture/operations/README.md). They call the same operations as the editor."""

from typing import Any

from ...document import Workflow
from ...event_values import jsonable
from ...messages import msg
from ...node import Input, Node, Output, node
from ...operations.errors import Failed, Invalid
from ...suggest import suggestions

WORKFLOW = "The saved workflow's id, from List Workflows"
# How a workflow waited for ended, when it didn't succeed: a sentence each, as translated.
ENDED = {
    "failed": msg("“{name}” failed: {why}"),
    "cancelled": msg("“{name}” was cancelled: {why}"),
    "held": msg("“{name}” was held: {why}"),
}
# And when the run gave no reason.
ENDED_BARE = {
    "failed": msg("“{name}” failed"),
    "cancelled": msg("“{name}” was cancelled"),
    "held": msg("“{name}” was held"),
}


@suggestions("workflows")
async def saved_workflows(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [{"value": w["id"], "label": w["name"]} for w in ops.list_workflows()]


@node("workflows.list", label="List Workflows", category="Workflows", cache=False)
class ListWorkflows(Node):
    """The saved workflows, newest first: each one's id, name and when it was last saved."""

    workflows = Output("json")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_workflows()
        return {"workflows": found, "count": len(found)}


@node("workflows.get", label="Get Workflow", category="Workflows", cache=False)
class GetWorkflow(Node):
    """A saved workflow's document, as JSON (docs/graph/model.md#workflow-document)."""

    workflow = Input(str, suggest="workflows", description=WORKFLOW)
    document = Output("json")
    name = Output(str)

    def run(self, workflow: str) -> dict:
        doc = self.ctx.ops.get_workflow(workflow.strip())
        return {"document": doc, "name": doc.get("name", "")}


@node(
    "workflows.save",
    label="Save Workflow",
    category="Workflows",
    side_effects="Saves a workflow, new or over one",
)
class SaveWorkflow(Node):
    """Save a workflow's document, written whole as Get Workflow gives one
    (docs/ai/building-workflows.md#saving). What's left out is filled in: ids, the format's
    version, names. It's checked first, and if anything's wrong nothing is saved and the node
    fails saying each problem, where it is and what would fix it. A locked workflow is refused,
    and so is one the user has open with unsaved changes: ask them to save it first. Outputs
    the workflow's id, Saved (false if it was saved like this already) and the warnings,
    problems that didn't stop it."""

    document = Input(
        "json",
        description="The workflow's document, as Get Workflow gives one",
        approvals_inside=True,
    )
    workflow = Input(
        str,
        suggest="workflows",
        description="Save over this saved workflow; empty for the document's id, or a new one",
    )
    workflow_out = Output(str, id="workflow", name="Workflow")
    saved = Output(bool)
    warnings = Output("json")

    def run(self, document: Any, workflow: str) -> dict:
        done = self.ctx.ops.write_workflow(document, workflow, self.ctx.cause)
        return {k: done[k] for k in ("workflow", "saved", "warnings")}


@node(
    "workflows.delete",
    label="Delete Workflow",
    category="Workflows",
    side_effects="Deletes a saved workflow",
)
class DeleteWorkflow(Node):
    """Delete a saved workflow. Workflows that link it keep their instances, which fail to run
    until it's back (docs/graph/groups.md#linked-workflows). Outputs the id deleted."""

    workflow = Input(str, suggest="workflows", description=WORKFLOW)
    deleted = Output(str, id="workflow", name="Workflow")

    def run(self, workflow: str) -> dict:
        return {"workflow": self.ctx.ops.delete_workflow(workflow.strip(), self.ctx.cause)}


@node(
    "workflows.lock",
    label="Lock Workflow",
    category="Workflows",
    side_effects="Locks a saved workflow",
)
class LockWorkflow(Node):
    """Lock a saved workflow so nothing changes it, workflows and agents included, until the
    user unlocks it in the editor (docs/graph/model.md#locked-workflows). There's no Unlock
    node. Outputs the workflow, and Changed, false if it was locked already."""

    workflow = Input(str, suggest="workflows", description=WORKFLOW)
    workflow_out = Output(str, id="workflow", name="Workflow")
    changed = Output(bool)

    def run(self, workflow: str) -> dict:
        workflow = workflow.strip()
        return {
            "workflow": workflow,
            "changed": self.ctx.ops.lock_workflow(workflow, self.ctx.cause),
        }


ZONE = "A State zone's place in the workflow, its State Output's path, from List Zone \
State; empty for every zone"


@node(
    "workflows.list_zone_state",
    label="List Zone State",
    category="Workflows",
    cache=False,
)
class ListZoneState(Node):
    """The state a workflow's State zones keep between runs (docs/graph/zones/kinds.md#state),
    by zone and key, from Start up to Limit: each one's Zone, Key, Values (by state item id),
    Last Run and Run Count. Total is how many there are, of which States holds a page."""

    workflow = Input(str, suggest="workflows", description=WORKFLOW)
    zone = Input(str, description=ZONE)
    limit = Input(int, default=50, min=1, max=1000, description="The most states to give")
    start = Input(int, default=0, min=0, description="How many states to skip, for the next page")
    states = Output("json")
    count = Output(int)
    total = Output(int)

    async def run(self, workflow: str, zone: str, limit: int, start: int) -> dict:
        found = await self.ctx.ops.list_zone_state(workflow, zone.strip() or None, limit, start)
        return {"states": found["states"], "count": len(found["states"]), "total": found["total"]}


@node(
    "workflows.reset_zone_state",
    label="Reset Zone State",
    category="Workflows",
    side_effects="Forgets the state a workflow's State zones keep",
)
class ResetZoneState(Node):
    """Forget the state a workflow's State zones keep, so each starts again from its starting
    values, as Reset on State Input does (docs/graph/zones/kinds.md#the-state-kept): every zone's,
    one zone's, or with All Keys off, one key's. Outputs the workflow, and how many states were
    reset."""

    workflow = Input(str, suggest="workflows", description=WORKFLOW)
    zone = Input(str, description=ZONE)
    all_keys = Input(bool, default=True, description="Every key's state; off, only Key's")
    key = Input(str, description="The key whose state to reset, with All Keys off")
    workflow_out = Output(str, id="workflow", name="Workflow")
    reset = Output(int)

    async def run(self, workflow: str, zone: str, all_keys: bool, key: str) -> dict:
        reset = await self.ctx.ops.reset_zone_state(
            workflow, zone.strip() or None, None if all_keys else key, self.ctx.cause
        )
        return {"workflow": workflow.strip(), "reset": reset}


@node(
    "workflows.move_group",
    label="Move to New Workflow",
    category="Workflows",
    side_effects="Makes a workflow and changes another",
)
class MoveToNewWorkflow(Node):
    """Move a group out of a saved workflow, with the groups nested in it, into a new saved
    workflow marked as an asset, and link it where it was: every instance of it becomes a linked
    one, keeping its links (docs/graph/groups.md#move-to-new-workflow). Set Asset Metadata
    describes it. Outputs the new workflow's id and its asset key."""

    workflow = Input(str, suggest="workflows", description=WORKFLOW)
    group = Input(
        str, description="The group's id in the workflow's document (Get Workflow), or its name"
    )
    name = Input(str, description="The new workflow's name; empty for the group's")
    workflow_out = Output(str, id="workflow", name="Workflow")
    key = Output(str)

    def run(self, workflow: str, group: str, name: str) -> dict:
        ops = self.ctx.ops
        wf_id = workflow.strip()
        groups = Workflow.model_validate(ops.get_workflow(wf_id)).groups
        want = group.strip()
        if want not in groups:
            named = [k for k, g in groups.items() if g.name == want and g.link is None]
            if len(named) != 1:
                raise Invalid(
                    f"No group “{want}” in that workflow"
                    if not named
                    else f"{len(named)} groups are named “{want}”: give its id"
                )
            want = named[0]
        moved = ops.move_to_new_workflow(wf_id, want, name=name, cause=self.ctx.cause)
        return {"workflow": moved["workflow"], "key": moved["key"]}


@node(
    "workflows.run",
    label="Run Workflow",
    category="Workflows",
    side_effects="Starts a run",
    slow=True,
)
class RunWorkflow(Node):
    """Start a workflow asset as a separate run, with values for its Group Input sockets by name
    or id (docs/automation/triggers.md#nodes). It goes through the queue like any run; a group
    instance runs a workflow inside this run instead.

    With Wait, this run lends its turn in the queue while the new one runs, then outputs its
    results by output name; the node fails if that run does. A workflow can't start a run of
    itself, directly or through others."""

    workflow = Input(
        str,
        suggest="assets",
        description="A workflow asset's key (lib:<workflow>:<group>), from List Assets",
    )
    inputs = Input(
        "json",
        default={},
        description="Values for its Group Input sockets, by name",
        approvals_inside=True,
    )
    wait = Input(
        bool,
        default=True,
        description="Wait for the run to finish and output its results; off, start it and go on",
    )
    run_id = Output(str, id="run", name="Run")
    results = Output("json")
    status = Output(str)

    async def run(self, workflow: str, inputs: Any, wait: bool) -> dict:
        if not isinstance(inputs, dict):
            raise Invalid("Inputs must be an object of values by input name")
        r = await self.ctx.ops.run_workflow(
            workflow.strip(), inputs, wait=wait, cause=self.ctx.cause
        )
        if not wait:
            return {"run": r.id, "results": {}, "status": r.status}
        if r.status != "succeeded":
            why = (r.error or {}).get("message")
            if not why:
                raise Failed(ENDED_BARE.get(r.status, ENDED_BARE["failed"]), name=r.name)
            raise Failed(ENDED.get(r.status, ENDED["failed"]), name=r.name, why=why)
        names = {s["id"]: s["name"] for s in r.output_sockets}
        results = {names.get(k, k): v for k, v in (r.outputs or {}).items()}
        return {"run": r.id, "results": jsonable(results, None), "status": r.status}

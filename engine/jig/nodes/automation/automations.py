"""Automation nodes (docs/automation/automations.md#nodes): what the Automations editor does,
through the same operations (docs/architecture/operations/README.md), so workflows and agents can
set up what runs on its own.

An automation is named by its id (List Automations has them). Triggers are given as JSON, in the
automation document's shape (docs/automation/automations.md#shape), such as
`[{"kind": "schedule", "repeat": "days", "days": [0, 1, 2, 3, 4], "times": ["08:00"]}]`."""

from typing import Any

from ...bindings import UNATTENDED
from ...messages import Message
from ...node import Input, Items, Node, Output, node
from ...operations.errors import Failed, Invalid
from ...suggest import suggestions
from ..common import FIELDS, changes_with, made_by, project_field


@suggestions("automations")
async def automation_ids(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [
        {
            "value": a["id"],
            "label": a["name"],
            "detail": a["summary"],
            "detail_said": a["summary_said"],
        }
        for a in ops.list_automations()["automations"]
    ]


AUTOMATION = "The automation's id, from List Automations"
TRIGGERS = (
    'A list of triggers, each one of: {"kind": "schedule", "repeat": "days", "days": [0, 1, 2, 3, '
    '4], "times": ["08:00"]} (Monday is 0); {"kind": "schedule", "repeat": "interval", "every": '
    '2, "unit": "minutes" | "hours" | "days"}; {"kind": "schedule", "repeat": "once", "at": '
    '"YYYY-MM-DDTHH:MM"}; {"kind": "schedule", "repeat": "cron", "cron": "0 8 * * 1-5"}; '
    '{"kind": "startup"}; {"kind": "calendar_event", "calendars": [ids, empty for any], "match": '
    '"text in the title, empty for any", "at": "start" | "end", "offset": minutes, negative for '
    'before}; {"kind": "mail_received", "accounts": [ids, empty for any], "folder": "inbox", '
    '"from": ["ana@example.org", "@example.com"], "subject": "text in it, empty for any", '
    '"subject_is": false, "missed": "skip" | "run_each"}; {"kind": "file_changed", "folder": '
    '"~/Inbox", "pattern": "*.pdf, *.png, empty for any", "depth": 0 for the folder alone or -1 '
    'for every subfolder, "changes": ["created", "changed", "deleted"], "missed": "skip" | '
    '"run_each"}; {"kind": "form_submitted", "sites": [site ids, empty for any], "match": "text '
    "in the form's name, empty for any\"}. Empty: it runs only when run by hand"
)
INPUTS = "Values for the workflow's Group Input sockets, by name or id"


def _bindings(ops: Any, key: str, values: dict[str, Any]) -> dict[str, Any]:
    """Input values by socket name or id, as the document's bindings by id. A value that is
    already a binding ({"kind": "event", "field": "time"}) is kept."""
    if not values:
        return {}
    if not isinstance(values, dict):
        raise Invalid("Inputs must be an object of values by input name")
    by_name: dict[str, str] = {}
    if key:
        wf = ops.runnable(key)
        by_name = {s.name: s.id for s in wf.groups[wf.root].interface.inputs}
    out = {}
    for k, v in values.items():
        sid = by_name.get(k, k)
        is_binding = isinstance(v, dict) and v.get("kind") in UNATTENDED
        out[sid] = v if is_binding else {"kind": "static", "value": v}
    return out


@node("automations.list", label="List Automations", category="Automations", cache=False)
class ListAutomations(Node):
    """Every automation, by name: its id, what it runs, its triggers (and in words, Summary), when
    it runs next (`next`, seconds since 1970) and how its last run went (`last`)."""

    automations = Output("json")
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        """What the chat or run that last wrote an automation had read from outside, which its
        name, notes and message may carry: its writer's reads (docs/architecture/safeguards/
        untrusted-content.md#how-long-it-counts)."""
        return made_by((outputs or {}).get("automations") or [], "automation")

    def run(self) -> dict:
        found = self.ctx.ops.list_automations()["automations"]
        return {"automations": found, "count": len(found)}


@node(
    "automations.create",
    label="Create Automation",
    category="Automations",
    side_effects="Creates an automation",
)
class CreateAutomation(Node):
    """Create an automation: a workflow asset to run, with these inputs, when its triggers fire
    (docs/automation/automations.md). Outputs it, with its id."""

    name = Input(str, default="Automation", description="The automation's name")
    workflow = Input(
        str,
        suggest="assets",
        description="A workflow asset's key (lib:<workflow>:<group>), from List Assets",
    )
    triggers = Input("json", default=[], description=TRIGGERS)
    inputs = Input("json", default={}, description=INPUTS, approvals_inside=True)
    enabled = Input(
        bool,
        default=True,
        description="Off, its triggers don't fire until it's enabled. On with no workflow yet, "
        "it starts off and turns on when it's first given one",
    )
    automation = Output("json")
    automation_id = Output(str, id="id", name="ID")

    def run(self, name: str, workflow: str, triggers: Any, inputs: Any, enabled: bool) -> dict:
        ops = self.ctx.ops
        key = workflow.strip()
        # On with nothing to run is left unsaid, as the editor's New leaves it: off until it's
        # first given something (docs/automation/automations.md#runs).
        said = {"enabled": enabled} if key or not enabled else {}
        a = ops.create_automation(
            {
                "name": name,
                "run": {"workflow": key or None},
                "triggers": triggers or [],
                "inputs": _bindings(ops, key, inputs),
                **said,
            },
            self.ctx.cause,
        )
        return {"automation": a, "id": a["id"]}


@node(
    "automations.update",
    label="Update Automation",
    category="Automations",
    side_effects="Changes an automation",
)
class UpdateAutomation(Node):
    """Change an automation: the fields picked as sockets, and Changes, an object of the fields to
    replace, as in the document: name, description, run (a workflow, as {"workflow": key}),
    inputs, triggers, overlap (skip or queue), notify (never, failures or always), project (the
    key of the one its runs run in, or null). Inputs can be by input name. Outputs the automation
    and its id."""

    automation_id = Input(str, id="id", name="ID", suggest="automations", description=AUTOMATION)
    changes = Input(
        "json",
        default={},
        approvals_inside=True,
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="The automation's name"),
            Input(str, id="description", default="", multiline=True, description="What it does"),
            Input(
                str,
                id="run",
                name="Workflow",
                default="",
                suggest="assets",
                description="A workflow asset's key (lib:<workflow>:<group>), from List Assets",
            ),
            Input("json", id="inputs", default={}, description=INPUTS, approvals_inside=True),
            Input("json", id="triggers", default=[], description=TRIGGERS),
            Input(
                "enum",
                id="overlap",
                options=[("skip", "Skip"), ("queue", "Queue")],
                default="skip",
                description="When its last run is still going as a trigger fires: skip this one, "
                "or queue it",
            ),
            Input(
                "enum",
                id="notify",
                options=[("never", "Never"), ("failures", "Failures"), ("always", "Always")],
                default="failures",
                description="Which of its runs say how they went",
            ),
            project_field("its runs run"),
        ],
        description=FIELDS,
    )
    automation = Output("json")
    automation_id_out = Output(str, id="id", name="ID")

    def run(self, id: str, changes: Any, fields: dict[str, Any]) -> dict:
        ops = self.ctx.ops
        changes = changes_with(changes, fields)
        if "run" in fields:
            changes["run"] = {"workflow": changes["run"].strip() or None}
        if "inputs" in changes:
            key = (changes.get("run") or {}).get("workflow") or (
                ops.get_automation(id.strip())["run"].get("workflow") or ""
            )
            changes["inputs"] = _bindings(ops, key, changes["inputs"])
        return {
            "automation": ops.update_automation(id.strip(), changes, self.ctx.cause),
            "id": id.strip(),
        }


@node(
    "automations.enable",
    label="Enable Automation",
    category="Automations",
    side_effects="Enables or disables an automation",
)
class EnableAutomation(Node):
    """Enable or disable an automation. A disabled one's triggers don't fire; Run Automation
    still runs it. Outputs the automation and its id."""

    automation_id = Input(str, id="id", name="ID", suggest="automations", description=AUTOMATION)
    enabled = Input(bool, default=True, description="On enables it, off disables it")
    automation = Output("json")
    automation_id_out = Output(str, id="id", name="ID")

    def run(self, id: str, enabled: bool) -> dict:
        id = id.strip()
        return {"automation": self.ctx.ops.enable_automation(id, enabled, self.ctx.cause), "id": id}


@node(
    "automations.delete",
    label="Delete Automation",
    category="Automations",
    side_effects="Deletes an automation",
)
class DeleteAutomation(Node):
    """Delete an automation. The workflow it ran stays. Outputs the id deleted."""

    automation_id = Input(str, id="id", name="ID", suggest="automations", description=AUTOMATION)
    deleted = Output(str, id="id", name="ID")

    def run(self, id: str) -> dict:
        return {"id": self.ctx.ops.delete_automation(id.strip(), self.ctx.cause)}


@node(
    "automations.run",
    label="Run Automation",
    category="Automations",
    side_effects="Starts a run",
)
class RunAutomation(Node):
    """Run an automation now, as Run Now does: a separate run with its inputs, enabled or not.
    Outputs the new run's id (List Runs follows it); fails if it can't start."""

    automation_id = Input(str, id="id", name="ID", suggest="automations", description=AUTOMATION)
    run_id = Output(str, id="run", name="Run")

    def run(self, id: str) -> dict:
        started = self.ctx.ops.run_automation(id.strip(), self.ctx.cause)
        if not started.get("run"):
            for k in ("error", "skipped"):
                if started.get(k):
                    raise Failed(Message.taken(started[k], started.get(f"{k}_said")))
            raise Failed("it didn't run")
        return {"run": started["run"]}

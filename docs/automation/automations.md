# Automations

> Status: **Implemented** for workflows and agents, with schedule and start-up triggers (`automations/`), and, from v0.2, calendar events, new mail and files changed. Other event triggers are **Planned**.

Automations are workflows that run on their own: on a schedule, when JIG starts, or when something happens. The editor is [editors/automations.md](../editors/automations.md). The mechanism underneath is [triggers.md](triggers.md).

## The idea

An **automation** is "run this, with these inputs, when that happens". It's the one place the user sets up anything that runs without them. What other tools call scheduled tasks, cron jobs or watchers are all automations, with different triggers. A to-do item is a task ([tasks.md](tasks.md)), not an automation, though an automation can create tasks.

An automation is like a group instance that runs on its own: it names a workflow (the definition) and sets its input values. The logic is always the workflow, which the user can open, test by hand, and reuse elsewhere.

## Shape

Stored in `data/automations/<id>.json`:

```jsonc
{
  "id": "…",
  "name": "Morning summary",
  "description": "Summarize yesterday's notes before work",
  "enabled": true,                                // "awaiting_run": true while it's off for having nothing to run (Runs)
  "run": { "workflow": "lib:6f1c…:root" },        // or { "agent": "agent:2b9e…", "message": "News on {time}?", "chat": true }
  "inputs": {                                     // Group Input values by socket id; unset ones use defaults
    "si_1": { "kind": "static", "value": "~/Notes" },
    "si_2": { "kind": "event", "field": "time" }  // event data of the trigger that fired
  },
  "triggers": [
    { "id": "a1b2", "kind": "schedule", "repeat": "days", "days": [0, 1, 2, 3, 4], "times": ["08:00"], "timezone": "", "missed": "skip" },
    { "id": "c3d4", "kind": "startup" }
  ],
  "overlap": "skip",                              // its last run is still queued or running: skip | queue
  "notify": "failures",                           // toasts for: never | failures | always
  "project": "project:4d2a…"                      // the project its runs run in, or null (library/projects.md)
}
```

- **What it runs:** a workflow asset, by link key (an asset's root or a group in it), or an **agent** with a message ([ai/agents/agents.md](../ai/agents/agents.md)), for "every morning, ask my research agent for news on X".
  - The message's `{field}`s are filled in from the trigger's event data (`{time}`, `{scheduled}`), as Format String fills them: a list, object, bool or null as JSON. A name the event hasn't is left as it's written.
  - With `chat` on (the default), the message and the agent's reply go to a new chat named after the automation, for the user to find later.
  - The run's source names the agent too, so its tool calls are asked about as an unattended agent's ([ai/tools/approving.md](../ai/tools/approving.md)).
  - Input bindings apply to workflows only.
  - A workflow or agent that doesn't exist is refused as it's set, when creating an automation or changing what it runs, with the nearest key when one is close. It isn't saved to fail when it runs. One deleted since is kept, by changes to the rest and by undo (a document given with its `id`), and its run fails saying it's missing.
- **Any number of triggers,** of the kinds automations own ([triggers.md](triggers.md#kinds)): schedules, start-up, calendar events, new mail and files changed now; task events, finished runs and webhooks later. Any one of them fires the automation. With none, it runs only with Run Now.
- **No conditions.** "Only if the folder has new files" belongs in the workflow, which can stop early (a Switch runs only the route it picks: [graph/execution/running.md](../graph/execution/running.md#lazy-inputs)). Keeping the decision in the graph means it can be tested by hand like the rest.
- **State:** `data/automations-state.json` is the engine's own record. It holds when each schedule is next due (so a restart can tell what it missed) and each automation's last 20 runs. Changing a trigger works out its next time afresh. Enabling an automation starts its schedules from then, rather than catching up.
- **A file that can't be read** is listed in the editor with the reason, and left alone.

## Inputs

Each Group Input of the workflow gets a value, as a group instance's inputs do, drawn with the same widgets:

| Binding | Value |
|---|---|
| Value (`static`) | Typed in the editor (the default) |
| From trigger (`event`) | A field of the firing trigger's event data (when it fired, an event's title, a message's sender, a file's path; later a task), for triggers that carry it; the socket's default when the firing trigger has none |

These are the bindings widgets use ([editors/layout-editor/interface-and-bindings.md](../editors/layout-editor/interface-and-bindings.md#bindings), one model in `bindings.py`), only the kinds that make sense without a screen. An automation's or a task's input that names a parameter, a data source or a control is refused. A task's workflow uses the same bindings, with the task's fields as its event data ([tasks.md](tasks.md#doing-a-task)), and the same sidebar section (`WorkflowTarget.svelte`). Changing what an automation runs clears its inputs, since they belong to the old workflow's sockets.

## Runs

- **The queue:** runs go through the run queue with the source `{"kind": "automation", …}` ([triggers.md](triggers.md#sources)), as **background** runs, which give way to the user's ([graph/execution/run-queue.md](../graph/execution/run-queue.md#run-priority)).
- **Run Now** (the editor, the Run Automation node, `POST /api/automations/{id}/run`) runs it at once as an **interactive** run, enabled or not, and always queues.
- **Overlap:** if the automation's last run is still queued or running when a trigger fires, *skip* drops the new one (recorded as skipped) and *queue* adds it.
- **Schedules are bounded.** A schedule's dates are in the years 1971 to 9000 and its `every` is at most 1,000,000; one outside them, or one the clock can't work out, is refused when it's saved. An automation stored with one anyway (a file written by hand) is listed as broken, and the engine starts without it. A clock set back, or one that was ahead when a schedule was worked out, brings its next time forward again.
- **Missed schedules:** a schedule due while the engine was down is skipped (recorded as missed, and logged). With `missed: "run_once"`, it's run once at start-up, however many times it was missed. Start-up triggers fire as the engine starts.
- **Disabling** stops its triggers and stops its runs that are queued or running; Run Now still works.
- **Nothing to run, disabled.** An automation made without a workflow or an agent, and without saying Enabled (the editor's New), starts disabled, since its triggers could only fail, and is marked `awaiting_run`. The first change that gives it something to run turns it on and clears the mark; the sidebar says why it's off until then.
  - Only that first time: taking what it runs away again never turns it off.
  - Once Enabled is set, by the user or a call, it's never turned on by itself again, whatever it's given. An automation saved before the mark existed has none, so it's left as it is.
  - Undo puts Enabled and the mark back as they were with the change that moved them.
- **Loops:** an automation can't start a run of itself. Run Automation, and Run Task for a task, refuse when the run asking is one of it, or was started (through a chain of runs) by one of it. And as a cover for the loops this doesn't see, such as two automations that answer each other's mail or a File changed trigger on a folder its own run writes to, an automation that starts more than **30 runs in a minute**, Run Now's among them, is **paused**: disabled, its queued and running runs stopped, with a failure in its history and an error in Info saying why. Turn it on again once the loop is fixed. The limit is `MOST_RUNS_PER_MINUTE` in `operations/automation.py`; a burst under it isn't touched, and one over it is never dropped without saying so.
- **Made after reading from outside:** an automation an agent made or changed in a chat that had read from outside (a page, a mail) starts each of its runs, Run Now's too, as having read what that chat had, so an agent in it asks before its side effects, until you change the automation yourself ([architecture/safeguards/untrusted-content.md](../architecture/safeguards/untrusted-content.md#how-long-it-counts)).
- **Notify:** a run's outcome is shown as a toast in every open editor for *failures* (the default) or *always*. *never* leaves it to Info and the history. An automation that can't start (its workflow is missing or has errors) is a failure. When Run Now can't start one, it's said once, by what asked (the editor's message, the node's error), and Info keeps it without a toast of its own.
- **History:** the Automations editor keeps each automation's recent runs, with their outcomes, and Info says which automation started a run.

## Nodes

Automations are operations ([architecture/operations/README.md](../architecture/operations/README.md)), so workflows and agents can manage them. An automation is named by its id. Triggers are given as JSON in the shape above, and inputs by Group Input name or id.

| Node | Does |
|---|---|
| Create Automation | Name, workflow asset, triggers, inputs and enabled; outputs the automation and its id. Enabled on with no workflow is left unsaid, so it starts off and turns on when first given one (Runs); off is said |
| Update Automation | Replace the fields given (name, description, run, inputs, triggers, overlap, notify, project), as sockets picked in its Fields ([graph/nodes/item-lists.md](../graph/nodes/item-lists.md#field-lists)) or in Changes, a socket winning; outputs the automation and its id |
| Enable Automation | Enable or disable one; outputs it and its id |
| Delete Automation | Delete one; the workflow it ran stays |
| List Automations | Every automation, with its triggers in words, its next run and its last run's outcome |
| Run Automation | Run one now, as Run Now does; outputs the run's id |

## Departures

Blender has no automations; JIG follows **Home Assistant's** where Blender is silent ([editors/automations.md](../editors/automations.md)).

| Behaviour | Others | JIG | Why |
|---|---|---|---|
| Conditions | Home Assistant's automations are triggers, conditions and actions | Triggers and one workflow; conditions are in the workflow | One place for logic, testable by hand |
| Triggers | n8n puts a trigger node in the workflow | The automation holds them ([triggers.md](triggers.md#departures)) | One workflow, many triggers and inputs |

## Open questions

- **Chaining** ("when this automation finishes, run that one") needs nothing new for now. One workflow can run both, in order, with Run Workflow set to wait. A *run finished* trigger can come with the event triggers if that proves clumsy.

# Run queue

> Status: **Implemented.** `engine/jig/runs/`.

Runs go into one queue in the engine and execute **one at a time**, whichever workflow they come from, so two workflows never compete for a model or the GPU. Light runs are the one exception ([below](#run-priority)). This page covers the queue: queuing runs and batches, what the queue shows, running a workflow by its key, where a run came from, and how the queue chooses the next run.

## The queue

Compiling happens when a run is submitted, so a workflow with errors never enters the queue.

- **Running again while running** adds another run (the Run button says Queue). The workflow's nodes keep showing the running run, and switch to the next when it starts.
- **Runs**, the count by the node editor's Run (1 to 100, kept per area), queues that many runs of the workflow at once, each its own in the queue, as ComfyUI's batch count does.
  - Run, Queue, Ctrl+Enter and Run Fresh use it; Run to Here doesn't.
  - The workflow is checked once. The Seed nodes move before each run from the seed of the one before: three runs of an Increment seed at 5 use 6, 7 and 8, and the node shows 8 ([nodes/math.md](../../nodes/math.md#seed)).
  - Only the last says it finished, though any says it failed.
  - Cancel stops the running one and the next starts, as in ComfyUI. **Cancel All**, beside it and in the queue's list, stops them all, the waiting ones first so none starts in its place.
  - `count` in `POST /api/run` queues them, sharing a `batch`. `?batch=true` on `POST /api/runs/{id}/cancel` is Cancel All.
- **After a reload,** a node editor takes up its workflow's running or waiting run again from the engine's queue, replaying its events, so the header offers Cancel as before. It takes up any user run of that workflow in the queue, so one started from another tab or window shows in this one's header too, and can be cancelled there.
- **The queue pop-over** in the node editor header, and the window's [System Notifications](../../editors/window/status-bar.md#system-notifications) from the status bar, list the running runs, the waiting ones and recent finished ones, from every workflow. Each shows what started it and, when it went before older runs, why. A waiting run can be moved to the front (**Run Next**) or removed. A running one can be stopped, or with Cancel All, every run one Run queued with it. `POST /api/runs/{id}/next` and `POST /api/runs/{id}/cancel` do these.
- **The status bar** shows the running run: the workflow, the node running now, two bars, the time so far and how many runs wait. The bars are that node's progress from `ctx.progress` (which moves without a value when the node reports none), over the run's progress in nodes.
- **Kept runs.** The engine keeps the last 50 runs. `DELETE /api/queue` forgets the finished ones.
- **A run by key.** `POST /api/run` takes a workflow's key in place of its document, `{key, inputs}`.
  - The key is a saved workflow's group (`lib:<workflow>:<group>`) or an asset library's (`lib@<library>:<workflow>:<group>`, [library/assets.md](../../library/assets.md#asset-libraries)).
  - The inputs are its Group Input values by socket name or id, as Run Workflow takes them, a name it hasn't refused.
  - It's run as it's saved, read only. What a library's group links inside that library is the library's. `GET /api/targets/<key>` gives its inputs and their menus.
  - Everything else that runs a workflow by its key (Run Workflow, automations, tasks, tools, data sources) takes a library's the same way. The Video Sequencer's Render Video runs Essentials' Render Sequence so ([editors/sequencer.md](../../editors/sequencer.md#rendering-a-video)).

**Where a run came from.** Each run records its **source**: the user, an automation and which trigger fired it, or the run whose Run Workflow node started it ([automation/triggers.md](../../automation/triggers.md#sources)). It's shown in the queue and on the run's outcome in Info, and written to its activity record.

## Run priority

Runs still execute **one at a time**, and a running run is never interrupted. What the queue decides is which waiting run goes next when one finishes. The aim: the user isn't kept waiting while they're working, and background runs never get stuck.

**Classes.** Every run is **interactive** or **background**, from its source:

| Interactive | Background |
|---|---|
| Run in the node editor, Run Now anywhere, a task's Run button, an API call; later a chat message and a widget button the user pressed | Automations' triggers; later widget timers and on-load refreshes, task events |

A run started by another run (Run Workflow) takes that run's class.

**Choosing the next run**, in order:

1. **Dependencies first.** A run that another run is waiting on goes next ("needed by …").
   - When a run waits for another (a *Run Workflow* node set to wait, Send to Agent), it **lends its turn**. It gives up its slot, the awaited run executes, and the waiter takes a slot back when that finishes, ahead of everything else.
   - This is priority inheritance: a background run awaited by an interactive one goes first. And the queue can't deadlock with one run holding the slot while waiting for one behind it.
   - A workflow that would start a run of itself, directly or through other runs, fails with a message instead.
   - Nodes of the waiting run that don't depend on the run it waits for may carry on meanwhile.

   A run waiting for the user's answer to an agent's question ([ai/tools/approving.md](../../ai/tools/approving.md)), or for [a while](../../nodes/dates.md#waiting-a-while), **steps aside** the same way (`RunManager.step_aside`). An agent's tool calls run inside its run and never queue ([ai/agents/behaviours.md](../../ai/agents/behaviours.md)).
2. **Run Next.** A run the user moved to the front goes next, once ("moved up").
3. **Overdue background runs.** A background run that has waited longer than the **maximum wait** (5 minutes by default) goes before interactive runs ("has waited 5 min").
4. **Interactive runs**, oldest first.
5. **Background runs**, oldest first.

**Quick before slow.** Within each class, **quick runs may go before slow ones** ("quick"). A run is *quick* when its workflow is expected to take under 5 seconds. That's worked out from its median duration over its last 10 successful runs. Before it has any, a run is quick when it uses no node marked slow (model calls and commands, [../nodes/writing-nodes.md](../nodes/writing-nodes.md#shape)). A slow run can be passed at most 3 times (a setting) or for at most the maximum wait, whichever comes first; after that, nothing passes it. Durations are kept in memory, so they start again when the engine restarts.

**Light runs go alongside.** The one-at-a-time rule exists so runs don't compete for a model. A run that can't use one doesn't need to wait for one. So there's a second slot for **light** runs, running beside a run that holds the main slot:

- **What's light.** A run is **light** when nothing in its required set is a node marked slow or a side-effect node. It's checked when the run is compiled, through groups and linked workflows (the plan is flat). Run Workflow is marked slow, since what it starts can be. An agent's run will never be light.
- **Side effects never overlap.** A run with a side-effect node (Save Text, a database write) keeps to the main slot even when it's quick, so two runs never write the same file at once. It still counts as quick for the order above.
- **Taking the light slot.** When the main slot is busy with a slow run, the next light run in the order above takes the light slot instead of waiting (the queue pop-over says "alongside"). When the main slot is free, light runs use it like any other.
- **One light slot** by default; 0 turns them off. A light run that takes long keeps its slot until it finishes, as any run does.
- **Still queued.** Light runs still go through the queue, the log and (later) approvals the same way.

The queue pop-over shows each run's class when it's background, the slot it runs in when it's alongside, and the reason when it went before older runs. The reason is in the run's activity record too.

**Settings.** The maximum wait, the pass limit and the light slots are in Preferences › System › Runs. They're saved as the variables `JIG_RUN_MAX_WAIT` (seconds), `JIG_RUN_PASS_LIMIT` and `JIG_LIGHT_RUNS` ([architecture/deployment/settings.md](../../architecture/deployment/settings.md#settings)), and read each time the queue chooses.

**In the code.** The policy is `choose()` in `runs/choosing.py`: a pure function of the waiting runs, the time and the settings, tested on its own with made-up runs and a made-up clock. `RunManager` holds the slots, and starts what `choose()` picks whenever a slot frees up.

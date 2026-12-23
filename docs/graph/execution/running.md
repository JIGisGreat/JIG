# Running a workflow

> Status: **Implemented.** `engine/jig/compiler/`, `engine/jig/executor.py`.

This page covers how a workflow becomes results: the steps from the saved document to a run, what the Group Output means, why previews never make anything run, Run to Here for trying part of a workflow, and lazy inputs, which let a switch run only the route it picks.

## Pipeline

```mermaid
flowchart LR
    A[Workflow JSON] --> L[Resolve links]
    L --> B[Flatten groups]
    B --> C[Prune from Group Output]
    C --> D[Validate]
    D --> E[Topo-sort & schedule]
    E --> F[Execute]
    F --> G[Results + preview values]
```

0. **Resolve links.** Linked definitions are filled in from their saved sources ([../groups.md](../groups.md#linked-workflows)).
1. **Flatten.** Group instances are inlined into one graph.
   - Node ids are namespaced by instance path (for example `n_4/n_2`).
   - Group Input and Group Output nodes inside an instance become pass-through connections to the instance's outer links.
   - Reroutes are removed.
   - The walk uses an explicit stack, so nesting depth is unlimited.
2. **Prune.** Starting from the root Group Output (a behaviour's Agent Output and Group Output, [ai/agents/behaviours.md](../../ai/agents/behaviours.md)), walk upstream over links. The nodes reached are the **required set**, and nothing else runs. Of the required set, a node behind a [lazy input](#lazy-inputs) runs only if its node asks for it. Pruning happens *after* flattening, so it also reaches inside groups: if an instance output is not used, the nodes that feed only that output are not run.
3. **Validate.** Check for cycles in the required set, type mismatches, and required inputs that have no link and no widget value. An input with no widget (a JSON value, an image) is required unless its node declares a default for it, `None` too: Update Layout's Page is null for a layout that flows, so it needn't be linked. Errors refer back to the original node and group, not the flattened id. Problems in nodes outside the required set don't block a run.
4. **Schedule.** Topologically sort the required set. Independent branches may run concurrently, which matters for async AI calls.
5. **Execute.** Start from what the Group Output (or the viewer) takes from, pull what each node needs, run it, and stream progress, errors and preview values to the editor.
   - A node starts as soon as what it needs is ready, so independent branches run concurrently.
   - Values are converted at every hop of their conversion chain, then coerced to the receiving socket's type. Widget values arrive as JSON, so without this a float socket could receive the integer `10`.
   - A sync `run()` executes on the event loop and must stay cheap. Slow work belongs in an `async` node.

## Group Output semantics

- **An unlinked socket.** If a Group Output socket has no link, it produces its default, or nothing.
- **Results.** At the root level, the Group Output values are the **workflow's results**. They're shown in the Info editor ([editors/info.md](../../editors/info.md)) and returned to API callers, then **discarded**. The engine never saves results on its own.
- **Side effects are nodes.** Anything persistent or external (saving a file, posting to an API, writing to a database) is a **side-effect node** that the user wires in on purpose. Like every other node, a side-effect node runs only if it is in the required set. So a side-effect node **must have at least one output** (Save Text outputs the path it wrote), so it can be linked toward the Group Output, directly or through other nodes. A Save Text node that isn't linked to the Group Output does nothing.
- **Links are the only order.** Two side-effect nodes with no link between them may run in either order, or at once. A Git Push linked only to its folder's name pushes before a Commit beside it has committed. So a side-effect node also outputs what it acted on:
  - Save Text its path and folder;
  - the Git nodes, Run Command and Python Script their folder;
  - a record, task or automation node its id.

  The next step links from it and runs after it: Git Pull → Save Text → Git Commit → Git Push, each Folder to the next. Where no value connects two steps, **Wait For** (Logic) does. It passes its Value on once every step linked into its After has run, and fails if one of them does. It can then wait a while too ([nodes/dates.md](../../nodes/dates.md#waiting-a-while)).
- **No Group Output.** A graph with no Group Output does nothing when run. The editor should warn about this.

## Previews are observers

A Preview node **does not cause evaluation**. If a node's output goes to a Preview and *not* (directly or indirectly) to the Group Output, that node is not run, and the Preview stays empty or stale.

A Preview shows a value only if its source node ran in that run: it was in the required set and not on a route a switch skipped ([below](#lazy-inputs)). So previews can be attached anywhere without making the workflow do extra work.

**Evaluate up to here.** Ctrl+Shift+click on a node links its first output (the next one on each further click, as in Blender) to the group's **Viewer**, a Preview node added the first time. It starts a *viewer run*: the run evaluates what that Preview needs instead of what the Group Output needs. That's `viewer` in `POST /api/run`, the Preview's engine path, so a viewer inside a group runs in the instance it was entered through. Nothing downstream runs and no results are produced. Other previews show values only if their source happened to be evaluated. This is an explicit action, so it doesn't change the rule above: previews still never cause evaluation in an ordinary run.

## Run to Here

**Run to Here** (▶ in a node's header, or its right-click menu) is a viewer run that stops at any node that runs, not only a Preview. `viewer` names the node. The run evaluates the node and everything it needs, then sends its outputs (`node_outputs`: `{node, outputs}` by output id).

- **Kept through later runs.** The node keeps showing its outputs through later runs, as every node keeps what an earlier run gave it ([editors/node-editor/nodes-and-links.md](../../editors/node-editor/nodes-and-links.md#output-previews)). The editor names those nodes in `watch`, and a run that reaches one sends its outputs again, never running it otherwise.
- **In Info.** Info has them as a result ("Node in “Workflow”").
- **Every output.** On-demand outputs ([../nodes/special-sockets.md](../nodes/special-sockets.md#on-demand-outputs)) are computed, since all of them are shown.
- **In a zone.** In a zone's body, it runs up to the node in the pass the zone's Inspection Index picks ([../zones/inspecting-and-editing.md](../zones/inspecting-and-editing.md#inspecting-a-pass)).

It's the one way to run something that isn't linked toward the Group Output. It exists for building workflows: run up to a point, check what comes out, carry on, with the cache keeping the steps already run ([caching](caching-and-live-runs.md#caching)). It runs side effects in what it reaches, like any run: a Save Text node run to writes its file. Ordinary runs still evaluate only what the Group Output needs.

## Lazy inputs

The walk back from the Group Output finds every node a run might need. But an input can be **lazy**: what feeds it runs only if its node asks for it. That's the difference between "use this" and "do this". A Set Environment Variable linked into a Switch's True sets its variable only when the Switch is on. Blender's Switch runs only the branch it picks, and JIG's does too.

**The model.** A run starts from what the Group Output (or the viewer) takes from, and pulls what each node needs. It stops at a lazy input. Once the node's other inputs are ready, its `needs()` says which lazy inputs to pull, and the run carries on down only those. A node runs if anything that runs needs it, and only once. So a node both routes use, or one the Group Output takes from too, runs whichever way the choice goes.

- **The switches.** Switch's False and True, and Index Switch's and Menu Switch's items, are lazy. Switch is if / else. For elif, chain Switches (one into another's False), or use a Menu Switch with one route per item, its Menu linked from whatever decides (a model's answer, a task, a widget):

  ```
  [Clean the bathroom] ──┐
  [Get groceries]     ───┤ Menu Switch ──→ Group Output
  [Walk the dog]      ───┘     ↑ Menu
  ```

  Each route is a group of whatever shape it needs. Only the value it hands back shares the switch's type, and a side-effect node outputs what it acted on ([above](#group-output-semantics)). There's no separate If node: Switch is Blender's, and the Add menu finds it under "if", "else" and "branch".
- **One after another.** First Non-Empty pulls its items one at a time, the next only when the one before gave nothing (empty text, an empty list). So a fallback's route runs only when it's needed: its `needs()` is asked again as each item arrives ([../nodes/special-sockets.md](../nodes/special-sockets.md#lazy-inputs)). What it didn't come to is skipped once it has its value.
- **Skipped nodes are named.** `run_started` still lists the whole required set. Once nothing left to run can pull a node, as when a switch decides, the run sends `nodes_skipped` with its path and the others found in the same round of decisions: one event, however many switches decided ([architecture/api.md](../../architecture/api.md#run-events)). So a route not taken stops looking queued while the rest runs. A tool run inside it sends its own, named under the node that called it. The queue's count of a run's nodes leaves them out from then on.
- **A route not taken is dimmed whole.** With the skipped nodes, the run names the reroutes and Previews their values would have passed through, followed through groups. It also names the outputs of group instances and muted nodes on the way (`path:output`), so a link out of a group only partly skipped dims too. The node editor dims them and their links until the next run, or until the header's dimming button clears them; clearing the cache doesn't. A Preview on one (directly, through reroutes, or out of a group only partly skipped) says it wasn't evaluated because a switch took another route, rather than show an earlier run's value ([editors/node-editor/nodes-and-links.md](../../editors/node-editor/nodes-and-links.md#nodes)).
- **Authoring** is in [../nodes/special-sockets.md](../nodes/special-sockets.md#lazy-inputs): `Input(..., lazy=True)`, `Items(..., lazy=True)` and a `needs()` method.
- **What stays as it is.**
  - Validation still checks every route. So an unfinished route is found while building and blocks the run, as an error in Blender's node tree does. Run to Here on a route tries it alone.
  - A run's priority still counts the side effects and slow nodes of every route, which can only make it wait more, never overlap.
  - A node editor run moves the seeds of every route's Seed nodes.
  - The cache, previews, watched nodes and Run to Here work on what ran: a route not taken sends no previews or outputs.

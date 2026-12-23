# Caching and live runs

> Status: **Implemented.**

Two things help while a workflow is being built in the node editor. The cache keeps each node's results, so changing one node doesn't run everything before it again. Live runs the workflow again as it's edited, the way Blender works out geometry nodes as they change. This page covers both.

## Caching

The cache is a tool for **building** workflows. While you work on one in the node editor, changing a downstream node doesn't run an LLM again, and only nodes whose values changed run. Runs started anywhere else always run fresh.

Each node's outputs are cached under a key made from its type, its version and the values it runs with: properties, inputs and items, after links are resolved and converted. A node whose key matches an earlier run reuses that run's outputs instead of running, and its streamed text is shown again.

- **Only the node editor's runs use the cache.** A run's `cache` mode is one of three:

  | Mode | Reads the cache | Stores results | Used by |
  |---|---|---|---|
  | `reuse` | Yes | Yes | Run, Run to Here and View Output in a node editor whose area has **Reuse Cached Results** on (the default) |
  | `refresh` | No | Yes | **Run Fresh** (Ctrl+Shift+Enter, or the Cache menu) |
  | `off` | No | No | Everything else: automations, a task's Run, Run Now, the API unless asked, chats and agents, dashboards' forms and widgets. Also the node editor with reuse turned off |

  A run started by another run (Run Workflow) takes the mode of the run that started it. So a sub-workflow called while building reuses its results too, and one called from an automation runs fresh.

- **Keys are built from values, not the graph.** A node that isn't cached still lets nodes downstream reuse their results when the value it produced is unchanged.
- **What a value names.** A node whose result depends on what one of its values names, not just the name, adds that to its key (`Node.cached_with`). Chat adds what its [model profile](../../ai/models/nodes.md#model-profiles) holds, so a reply made before the profile changed isn't reused.
- **Cached by default.** A node opts out with `cache=False` ([../nodes/writing-nodes.md](../nodes/writing-nodes.md#shape)): the file nodes do.
- **On-demand outputs.** A node with **on-demand outputs** ([../nodes/special-sockets.md](../nodes/special-sockets.md#on-demand-outputs)) is keyed on which of them the run uses too. So a result made without one isn't reused when it's needed.
- **Sampling.** An LLM call with a temperature above 0 is cached like anything else. Its seed is one of its values, and a seed of 0 ("random") is still the value 0. To get a new sample in the node editor, do one of these:
  - change the seed (a Seed node set to Increment or Random does before each run, [nodes/math.md](../../nodes/math.md#seed));
  - use **Clear Cached Result** on the node;
  - Run Fresh.
- **Clearing.** Each entry remembers which workflows and nodes (by engine path) stored or reused it. The header's **Cache** menu clears the workflow's results, or all of them. A node's right-click menu has **Clear Cached Result** for that node, or for every node inside a group instance. They are `DELETE /api/cache` with an optional `workflow` and `node`, and the **Clear Cache** node, which takes the same two.
- **JSON only.** Only JSON results are cached, and they're stored as JSON, so every hit is a fresh copy a node can't change for later runs. Failed and cancelled nodes aren't cached.
- **In memory, up to 256 MB.** The cache is in the engine's memory, shared by every workflow it runs. It drops the least recently used entries past 256 MB, and is lost when the engine restarts.
  - Its size is the entries' JSON plus the files their references name (images, geometry, tensors, materials, Media's recipes, [../images/image-values.md](../images/image-values.md#references)). Each file is counted once, however many entries name it. So a Repeat zone's passes in the node editor can't keep every pass's geometry while the cache lives.
  - A file stops counting when no entry names it, and is then let go as anything unused is ([../images/image-values.md](../images/image-values.md#kept-while-used)).
- **A reused node doesn't start.** It goes straight to finished (`node_finished` with `cached`, and no `node_started`), so it never shows as running. Each finished node says whether its result came from the cache (`cached`) or was put there (`stored`). The editor shows a database icon in the node's header: with a bolt when reused, plain when stored ([editors/node-editor/nodes-and-links.md](../../editors/node-editor/nodes-and-links.md#nodes)).

## Live runs

Blender works geometry nodes and the material preview out again as they're edited. JIG does it in a node editor area that asks for it.

**Live** is beside the Cache menu in the node editor's header, in its View menu, and a switch in the sidebar's settings. It's the area's own: off by default, and kept with the area (`live` in its state). A workspace or dashboard imported from a package, or a backup's window layout put back, arrives with Live off, unless the import keeps runs when shown ([library/sharing/importing.md](../../library/sharing/importing.md#trust-at-import)).

- **What starts a run.** While Live is on, a change to what runs runs the area's target again a moment after it settles, and while a value is [dragged](#live-while-dragging). A change to what runs is a value, a link, or a node added, removed or muted. A node moved, folded or renamed isn't, nor a group interface's [panels](../groups.md#panels) edited. Turning Live on runs it once.
- **What it runs:** the Viewer, while something is linked to it in the group the area shows, else the Group Output. Turning Live on is an explicit action, as Ctrl+Shift+click is, so the Viewer causing evaluation is the [viewer run](running.md#previews-are-observers)'s exception, not a new one.
- **It never starts a slow or side-effect node.** It reuses cached results whatever Reuse Cached Results says. A slow node whose result is cached is reused. One that would have to run, and every side-effect node, is held:
  - it's marked *needs a Run* (dashed), as is a zone with one in its body;
  - what needs it waits, and the rest of the run goes on;
  - the run ends *held*.

  So TripoSG is run once by hand, and the geometry after it is shaped live. A Save node never writes. As a side-effect node is never cached, it's held again after a Run, its tooltip saying so.
- **Nor what's seen or heard.** Play Sound and Notify change nothing outside the run, so agents use them without asking. But they're held as side-effect nodes are (`live=False` on `@node`, `live: false` in the descriptor): an edit never plays a sound or adds a notification.
- **The newest change wins.** A live run replaces the area's waiting one and stops its running one (`live` in `POST /api/run`, the area's id, in the tab it's from).
  - Live runs aren't in the queue's list or activity records. They don't move Seed nodes or keep a State zone's values, and say nothing as they start. One that ends with no Viewer to show it leaves a single line in Info, that it ran and what it gave (“Live run of “Name” finished in 0.01 s: Result = 3”), so "did anything happen?" has an answer. A Viewer shows its own values, and a held or failed run is said on its nodes.
  - A live run's line waits: each live run of an area's workflow replaces the line the one before it was waiting to write, which is written only once no other has finished for a second (`outcome.QUIET`), so a burst of runs, as a value is dragged, leaves at most one line, the last's: if the last was held, failed or had a Viewer, the burst leaves none. A line still waiting as the engine stops is written then.
  - One shows on the nodes as it starts, unless a run started by hand is showing.
  - A thread can't be stopped where it is. So a stopped run's work in one (a boolean, a realize, a Proximity, Sample Nearest or Raycast search) stops at its next step. The run ends, its slot free for the next, only once it has. So quick edits on a slow graph never pile up threads (`stopping.py`).
- **Alongside.** A live run is always [light](run-queue.md#run-priority), since it runs nothing slow, so it takes the light slot while a slow run holds the main one.

Where Live departs from Blender is in [Departures from Blender](README.md#departures-from-blender).

### Live while dragging

While a button is held (a number scrubbed, a link dragged), or a move without one is under way, what runs is looked at every 50 ms at most. A change runs as soon as the area's last live run has ended, with the value as it is then. Runs go one at a time, at their own pace, and never pile up (`workflow/live-pacer.ts`).

- **Slow runs wait.** While the area's last live run took longer than 250 ms, start to end, a drag runs nothing until it's let go.
- **Letting go** runs the value let go of, unless it's the one last sent.
- **The 3D Viewer** keeps what it shows until the next geometry is read, and stops reading one a newer has replaced.

Moving nodes looks at nothing. What runs is compared first by reference, a moved node being a new object with the same data, and the document is made only when that finds a change (`workflow/run-shape.ts`). So dragging nodes with Live on costs what it does with it off.

**Where the time goes,** measured on a grid with UVs, on a desktop: the engine takes about 5 ms to start a small live run and report it ended, so values follow a drag closely.

For geometry, writing the binary glTF the 3D Viewer asks for is the slowest part:

- **Faces:** about 8 ms at 10,000 faces, 70 ms at 100,000 and 1 s at a million, normals and all (down from 15 ms, 165 ms and 2 s without them). Loose edges are found by a sorted search, and only the corners that differ from their point's (a seam's) are sorted to find the ones alike.
- **Instances** are a glTF node each, their matrices made at once: 10,000 in 50 ms, 100,000 in 0.4 s and a million in 5 s, mostly the JSON (down from 0.47 s, 4.6 s and 46 s).
- **In the browser,** reading it takes 4 ms at 100,000 faces and 42 ms at a million.
- **In the cache,** keeping the geometry takes about 15 ms at 100,000.

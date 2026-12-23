# Zones

> Status: **Implemented**: the Repeat zone, which is also the while loop, and the For Each zone, as Blender's geometry nodes have them: compiled, run, drawn and edited in the node editor, and their passes shown. The State zone, state kept between runs as Blender's Simulation zone keeps it: compiled and run, its state kept between runs, listed and reset by operations and nodes, drawn, placed and its state shown in the node editor, and timed at scale (`npm run perf -- state`). Geometry and Material items, and what a pass makes let go as the zone moves on.

A **zone** is a pair of nodes, an Input and an Output, with nodes between them that run once per **pass**. It's how a workflow loops, and how it keeps values from one run to the next.

JIG has three zones. **Repeat** runs its nodes a number of times, or until told to stop, each pass building on the last. **For Each** runs them once for each item of a list. **State** runs them once a run, and keeps what they give for the next run: a counter, a running total, what's new since last time.

The graph never has a cycle: a pass's values go round only through the zone's own items. Everything else inside a zone is an ordinary graph.

## Its pages

- [The three zones](kinds.md): which zone to use, and what Repeat, For Each and State each take and give, and how the State zone's state is kept.
- [How a zone runs](how-zones-run.md): which nodes are in a zone, zones in groups and inside each other, how a zone is compiled and run, its cache, and what a pass makes.
- [Inspecting and editing zones](inspecting-and-editing.md): seeing one pass's values, the events and progress a zone sends, and zones in the node editor.

The departures from Blender and the open questions are below.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| While loops | None: a Repeat zone runs Iterations times | Continue on Repeat Output ends it after a pass, Iterations then the most | Polling, retrying and "until it's good enough" are common in workflows; one zone does both |
| What For Each goes over | A geometry's elements | The items of any list output (JSON, images, messages…), a value that isn't one a list of one | JIG's lists come from files, models and JSON ([nodes/data.md](../../nodes/data.md#lists)), and an Image output can hold a batch |
| For Each's inputs | Input items, fields evaluated per element | None: values outside link into the body, the same in each pass | Without fields, an outside value needs no item to reach a pass |
| For Each's results | Main items become attributes; generation items are joined | Each result item gathered into a list, in the list's order | A list per result is what the next step takes |
| Passes at once | Evaluated as Blender evaluates a tree | At Once, 1 by default | Side effects stay in order and a local model isn't asked twice at once, unless the user says |
| Inspection Index | Changing it shows that iteration at once | It shows at the next run | Runs are explicit; the cache makes that run cheap |
| The name | Simulation Zone (Simulation Input, Simulation Output) | State Zone (State Input, State Output), found by "simulation" too | A run isn't a simulated time step: what it's for here is keeping values between runs, a feed's last post or a running total, which "simulation" doesn't suggest |
| Where the state is kept | Cached or baked per frame, in memory or on disk | Kept in the database when a run finishes, by workflow, zone and Key | A run isn't a frame: runs come from anywhere, at any time, and the state must outlast the engine |
| Deleting or copying one of a pair | Takes that node alone, leaving the other unpaired | Takes both | A lone zone node can't run, and nothing is gained from making one |

## Open questions

- **Accumulating.** A Repeat zone with Get List Item covers running totals. Blender has no accumulating For Each, but a workbench could offer an Accumulate Zone that does. Wait for a need before adding one.

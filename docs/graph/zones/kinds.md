# The three zones

> Status: **Implemented**.

This page covers what a zone is, how to choose between the three, what each zone's nodes take and give, and how the State zone keeps its state between runs. Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## Zones

A **zone** is a pair of nodes, an Input and an Output, with its **body** between them. The body is ordinary nodes, linked as any are, that run once per **pass**. The editor draws the zone as a tinted region behind the pair and its body, as Blender does. JIG has three zones, which differ in how often the body runs and what, if anything, carries over:

| | **Repeat** | **For Each** | **State** |
|---|---|---|---|
| **The body runs** | Iterations times, or until Continue is off | Once per item of a list | Once a run, or not at all with Skip on |
| **Each pass starts from** | What the pass before gave; the first, the starting values | Its own item (Element and Index), nothing from other passes | What the last run kept; the first run, the starting values |
| **What carries over** | State items, from pass to pass within one run | Nothing: passes are independent, and may run at the same time | State items, from run to run, kept when a run finishes |
| **It gives** | The state after the last pass | Each result as a list, one per item, in the list's order | The state this run made, which the next run starts from |
| **Like** | `for i in range(n)`, and `while` | `for item in items` | A variable kept between calls |
| **For** | Refining a draft until it's good enough, polling, retrying | Doing the same to each file, row or message | Counters, running totals, what's new since last time |

**Which one?**

- **Values that matter only within one run** need a loop. Use Repeat when each pass builds on the last, and For Each when every item is done the same way on its own.
- **Values that must still be there next run**, whether it's run by hand, from an automation or as a tool, need a State zone. It's the only zone whose values outlast the run.

A Repeat zone of 10 passes run 10 times starts from the starting values each time. A State zone run 10 times has counted to 10.

**No cycles.** The graph stays acyclic: a pass's values go round only through the zone's own items, never through a link back. Everything else about a body is an ordinary graph: lazy inputs, groups, Previews, the cache and Run to Here work inside one, each per pass.

**In the Add menu** they're in **Logic › Zones**: Repeat Zone, For Each Zone and State Zone. The loops are found too by "loop", "while", "for" and "iterate", and the State zone by "counter", "running total", "since last run" and "simulation".

**Node types.** They're `logic.repeat_input`, `logic.repeat_output`, `logic.for_each_input`, `logic.for_each_output`, `logic.state_input` and `logic.state_output`, of the kinds `zone_input` and `zone_output`. As in Blender, the Input names its Output (`pair`, [../model.md](../model.md#workflow-document)), and the Output keeps the zone's items, which the Input shows. The Add menu lists a zone by its Input, which names the zone (`zone`, "Repeat Zone"), and places its Output with it. State Output is `keeps`, the zone whose state the sidebar shows.

## Repeat

The Repeat zone carries **state items** from each pass to the next. They're a list the user edits, as other [item lists](../nodes/item-lists.md) are, each item a name and a type: any type a value has, Any by default. With a Geometry item it builds a geometry pass by pass, as Blender's Repeat zone does, each pass from the one before's ([What a pass makes](how-zones-run.md#what-a-pass-makes)). The list is the pair's, shown on both nodes:

- **Repeat Input** takes **Iterations** (an integer, 1 by default) and each item's starting value. It gives **Iteration** (the pass, counting from 0) and each item's value in this pass.
- **Repeat Output** takes each item's value for the next pass, and **Continue** (on by default). It gives each item's value after the last pass.

The first pass starts from Repeat Input's values. Each later pass starts from what the one before gave Repeat Output. Iterations of 0 or less runs no pass, and Repeat Output gives the starting values.

**A while loop** is a Repeat zone with Continue linked. The zone stops after the pass that turns it off, and Iterations is then the most it runs.

- **Read as a pass ends.** Continue is read as a pass ends, so a pass that turns it off still counts, and its values are the zone's results.
- **At least once.** The body runs at least once (a do-while). To check before the first pass, put the zone on a [Switch](../execution/running.md#lazy-inputs)'s route.
- **No ceiling** on Iterations beyond the number itself, as in Blender. A run is stopped as any run is ([Running a zone](how-zones-run.md#running-a-zone)).

```
Repeat Input ──Text──→ [Ask the model to improve it] ──→ Repeat Output ──Text──→ Group Output
   ↑ Iterations 5                      └──→ [Is it good enough?] ──(not)──→ Continue
```

## For Each

The For Each zone runs its body once per item of a list, and gathers what each pass gives into lists:

- **For Each Input** takes **List** and **At Once** (an integer, 1 by default), and gives **Element** (the item, Any) and **Index** (its place, from 0).
  - List takes any output. A list of any kind, such as Load Folder's Contents, Split String's or VAE Decode's Images, goes item by item. Anything else is a list of one. Text is made a list with [Parse List](../../nodes/data.md#lists).
- **For Each Output** has **result items**, a list the user edits. Each takes a value per pass, and gives a list of them, one per item, in the list's order, whatever order the passes finished in.
  - A result typed Image gives an Image socket holding the list, as VAE Decode's Images does, so it links straight into Save Image or another For Each.
  - Any other type gives a JSON list.
  - Saved workflows keep their links: only an Image result's socket changed, and Image links to JSON as it did.

**At Once** is how many passes may run at the same time; below 1 counts as 1.

- **At 1** they run one after another, in order. That keeps side effects in order, and doesn't ask a local model for several answers at once.
- **Raised,** that many passes overlap, as a run's independent branches do, each taking the next item as one ends. That suits a model behind an API.
- **Results** are in the list's order either way. A failed pass cancels those running beside it.

**Empty and single values.** An empty list runs no pass, and each result is an empty list. A List that isn't a list (one image, an object, text) is a list of one, with a pass for it. List was once JSON and is Any now, so an Images output links straight in without Make List and Get JSON Value. Saved workflows load as they were, the socket's id unchanged.

**Passes don't share values.** To carry something from one item to the next (a running total, a summary that grows), use a Repeat zone with [Get List Item](../../nodes/data.md#lists) at Iteration, and Iterations from List Length.

## State

The State zone keeps **state items** from one run to the next, as Blender's Simulation zone carries its state from frame to frame: a counter, a running total, what was seen last time. Its items are a list the user edits, as Repeat's are:

- **State Input** takes each item's starting value, a **Key** (empty by default) and **Reset** (off). It gives:
  - each item's value for this run;
  - **Since Last Run:** seconds since the run that last kept the state ran the zone, as Blender's Delta Time; 0 the first time;
  - **Last Run:** when that was, as ISO 8601 in the engine's time zone, as Current Time gives it; empty the first time;
  - **Run Count:** how many runs have kept it, from 0.
- **State Output** takes each item's next value, and **Skip** (off by default). It gives each item's value: the next, or with Skip on, the value as it came.

**Once a run.** Its body runs once a run, a single pass that is the zone's own. No `zone_pass` is sent. Its nodes' events and records are sent as any node's are, with no pass named, and an error in it names no pass.

**Skip**, as Blender's, passes the state through unchanged without running the body. It's read first, running only what it takes from the body. If it's on, the rest of the body is skipped, shown as a switch's untaken route is. Muting the zone gives the values it came with, and keeps nothing.

**Not a state machine, though it can hold one.** A state machine is in one of a few named stages at a time, and moves between them by rules. The State zone only keeps values. But keep the stage as a String item, and let what it says pick what each run does, and the zone holds one.

For example, a workflow an automation runs every hour to chase a quote request might keep Stage:

- "sent" first;
- "reminded" once a day has passed with no reply, after sending a reminder;
- "replied" when the reply comes, after filing it.

Each run does what its stage says and gives the next one. With the request's id as Key, each request has a stage of its own.

### The state kept

- **Whose:** one state per zone of a workflow, at its Output's path. So each group instance's zone has its own, and a zone in a linked workflow's group keeps its state for the workflow run. It's shared by every way the workflow runs: by hand, from an automation, from Run Workflow, as a tool.

  A group run on its own, as its asset (`lib:<workflow>:<group>`), has no instance to keep its zones' states. So they're kept apart, the group's id and `>` before their paths. No instance's or the root's zones' states are mixed with them, and List and Reset Zone State show them.
- **Key:** which of the zone's states a run uses. Each is kept apart from the others, and starts from the starting values. Empty, there's one state, which every run takes up.

  It's for a workflow run for several things that each need a memory of their own. Link a feed's address to Key from a Group Input, and have an automation run the workflow for three feeds. Each feed takes up where its own last run left off, not where the last feed's did, and its Run Count and Since Last Run are its own. A key typed in the field rather than linked just picks another single state.

  **Reset** starts its key again, as the first run does. List and Reset Zone State show and clear each key's state (below).
- **When it's kept:** when a run finishes without failing, all its zones' states at once.
  - A failed or stopped run leaves them as they were.
  - So does a viewer run (Run to Here, Ctrl+Shift+click), which reads the state but keeps nothing.
  - With Skip on, nothing is kept: the state, Last Run and Run Count stay as the last run left them. So Since Last Run grows until a run doesn't skip, and "skip until an hour has passed" works.
- **What's kept:** each item's value by its id, as JSON, between runs, as it can't be between passes.
  - A value JSON can't hold fails the run, naming the item.
  - A picture or Media it keeps, a reference to the cache's file, keeps that file there while it does ([../images/image-values.md](../images/image-values.md#kept-while-used)).
  - An item added since starts from its starting value. One whose type has changed converts its kept value as a link would, or starts from its starting value if it can't.
  - A workflow not saved yet keeps its state under its id until the engine next starts.
- **One run at a time:** a run holds a state from reading it until it has kept it or failed.
  - So a second run of the same state waits for the first, lending its turn in the queue, and shown as waiting for it.
  - A run started by the one holding it, which that run waits for, fails, saying so, since neither would go on.
  - A zone run twice in one run (a tool's, called twice by an agent) takes up where it left off. Two calls at once (For Each's passes calling one tool) take turns, so neither's is lost.
- **Where:** in the database's `system` as JIG's own, `zone_state`, a record per workflow, zone and key ([architecture/database/records.md](../../architecture/database/records.md#two-databases)).
  - It's dropped with its workflow, at start-up too for one deleted while the database couldn't be reached. A run holding a state as its workflow's deleted keeps nothing.
  - A zone's is dropped when its workflow is saved without it (its State Output deleted, its group moved out).
  - It's never copied with a workflow: a copy is a new workflow, starting from the starting values.
- **Seen and reset:**
  - **List Zone State** (Resources › Workflows, `GET /api/workflows/{id}/zone-state`) gives a workflow's states, or one zone's, by zone and key, a page at a time: **Limit** (50 unless set) and **Start** (how many to skip). It gives **Total**, how many there are, and for each one its **Zone** (its State Output's path, a group instance's inside it as `instance/node`), **Key**, **Values** by item id, **Last Run** and **Run Count**.
  - **Reset Zone State** (`POST …/zone-state/reset`) forgets a workflow's states, a zone's, or with All Keys off one key's. Each then starts again, as Reset on State Input does. It gives how many it forgot. A run holding a state as it's reset keeps what it gives when it finishes.
  - Both are announced as `zone_state`, as each run's save is ([architecture/operations/how-it-works.md](../../architecture/operations/how-it-works.md#keeping-views-current)).

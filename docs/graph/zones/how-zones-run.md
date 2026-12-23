# How a zone runs

> Status: **Implemented**. `engine/jig/compiler/membership.py` and `compiler/zones.py`, `engine/jig/zone_runner.py`, `engine/jig/made.py`.

This page covers which nodes are in a zone's body, zones in groups and inside each other, how the compiler and executor run a zone, how its passes are cached, and how what its passes make is let go as it moves on.

## What's in a zone

Blender's rule decides which nodes are in a zone's body, from links alone. No node says which zone it's in:

- **A node is in the body when it's linked, directly or through other nodes, from the zone's Input.** It depends on the pass, so it runs in each one. A node past the Output isn't, unless it's linked from the body by another way.
- **A node that feeds the body but isn't linked from the Input is outside.** It runs once, before the zone, and its value is the same in every pass. So a model call whose prompt doesn't come from Element or Iteration asks once, not once per item. Link a pass's value into it (into its Seed, for a new sample each pass) to make it part of the body.
- **Values leave a body only through the Output.** A link from a node in the body, or from the zone's Input, to anything outside but the zone's Output is invalid. Blender draws it red, and so does JIG, and a run with one fails to compile, naming it. Repeat Output's and For Each Output's own outputs link anywhere.
- **What feeds the Output without being linked from the Input** is outside, so it's the same in every pass. That's valid, as in Blender.
- **A field** from outside may be used in a body, but no zone's items carry one. A field linked into a zone's Input or Output is refused ([../fields.md](../fields.md#where-a-field-goes)).
- **Pruning is per pass.** In a pass, only what Repeat Output (its items and Continue) or For Each Output (its results) takes from runs, as only what the Group Output takes from runs in a group.

Reroutes are followed through, as everywhere. Frames are layout only.

## Groups and nesting

- **Nested zones.** A zone whose Input or Output is linked from another zone's body is nested in it, as in Blender, and the pair and its body are in the outer body. A node linked from two zones' Inputs is in the inner one. Two zones each partly inside the other are an error on both, and so is a node in two zones neither inside the other. Nesting depth is unlimited, and compiling and running use explicit stacks, never recursion.
- **Groups in a body.** A group instance in a body runs whole in each pass, its contents flattened as any instance's are.
- **Zones in groups.** A zone inside a group definition runs in each instance, as its other nodes do. The pair and its body are always in one group: links never cross a group's edge, so a zone can't.
- **Make Group** (Ctrl+G) of a selection that holds a whole zone (the pair and its body) moves it into the group. One that holds part of a zone (the pair without its whole body, or one node of the pair) is refused, saying what's missing. Grouping nodes of a body alone is fine: the instance is in the body.
- **Muting** either node of a pair mutes the zone. It gives what no pass gives: the starting values, or empty lists.
- **A State zone is never inside another zone**, whether a Repeat's, a For Each's or another State zone's body, nor in a group instance in one, where each pass would save over the last. The compiler refuses it, on its Output. Zones inside a State zone's body are fine, and run their passes in its one pass.

## Running a zone

The compiler (`compiler/membership.py`, `compiler/zones.py`) finds each pair and works out from links which zone each node is in. It makes the zone one step of the plan around it, at its Output's path.

- **The step's inputs** are the Input's, then what the body takes from outside it, so the step waits for them.
- **Its body** is a plan of its own. Its outputs are what the Output takes in a pass, and its nodes take each pass's values from the Input.
- **Errors** are named on the nodes, and only for zones a run reaches: a lone Input or Output, two Inputs for one Output, a link leaving a body, a link back into a zone from its body, zones that overlap without nesting.

The executor runs a zone's step in `zone_runner.py`. Each pass is its body's plan run by an executor of its own, with the pass's values as the Input's outputs and what the body takes from outside already done:

- **The zone is one step of its plan.** Everything it needs from outside runs first, once, and the zone starts when that's ready, as any node does. A [lazy input](../execution/running.md#lazy-inputs) that doesn't pull the zone's Output skips the whole zone.
- **Each pass runs the body's plan** with the pass's values as its inputs, and pulls from the Output as a run pulls from the Group Output. Switches in the body decide in each pass.
- **A failed pass fails the zone,** and the run with it, as a failed node does. The error is the node's, with the pass after it ("…, in pass 2"). In a zone inside another, the outer zone's pass comes first ("…, in pass 0, in pass 2").
- **Stopping a run** stops a zone between passes, however quick they are, and inside one, cancelling what's running, as anywhere.
- **Values carried between passes** are passed as they are, never made JSON on the way, so a pass gets exactly what the one before gave.
- **A run's priority** counts the body's slow and side-effect nodes as it counts every other node's ([../execution/run-queue.md](../execution/run-queue.md#run-priority)).

A zone node can't be run on its own: Run Node and node tools don't offer the zone types, since a pair means nothing apart. A workflow with zones runs as a tool or from Run Workflow as any workflow does.

## Caching

Each pass's nodes are cached by their values, as any node is ([../execution/caching-and-live-runs.md](../execution/caching-and-live-runs.md#caching)). A pass whose nodes get the same values as in an earlier run reuses that run's results.

- **Only what changed runs.** Running a loop again after changing a step near its end reruns only that step, in each pass. Changing one item of a For Each's list reruns only that item's pass.
- **Outside the body,** nodes run once and are cached once.
- **Clearing.** Clear Cached Result on a node in a body clears every pass's entry for it.
- **Nothing about the zone itself is cached:** its passes are.

## What a pass makes

A pass's geometry, pictures, Media and materials are files in the cache, referred to by the values that name them ([../images/image-values.md](../images/image-values.md#kept-while-used)). Such a file is kept an hour after nothing names it. So a Repeat zone moving a mesh of a million points a thousand times would leave a thousand of them. Instead, what a Repeat or For Each zone's passes make is let go as the zone moves on (`made.py`):

- **A pass's own files** are what it wrote that the cache didn't have. A file that something outside the pass and the zones it's in has too is no longer its own, and waits for the sweep as any does. That's a file written again, or read, by a branch beside the zone or a pass beside it at the same time.
- **Let go when nothing names it.** After each pass, and as the zone ends, each of the passes' own files is deleted at once unless it's named by:
  - the values the zone gives on (a Repeat's items for the next pass, a For Each's results, the zone's results at the end);
  - the events sent or held to send (the inspected pass's Previews);
  - the result cache.

  So a Repeat zone run from an automation keeps the starting geometry and the last. One built in the node editor keeps each pass's while the cache names them, as it keeps any node's, until those files push the cache past its size and the oldest entries go ([../execution/caching-and-live-runs.md](../execution/caching-and-live-runs.md#caching)).
- **Handed on.** What the zone's results name belongs to its own zone. In a zone inside another, it's let go as that one moves on, or by the sweep at the outermost. A failed or stopped zone's files are the sweep's, as is anything a node still working in a thread writes for a stopped pass afterwards.

A State zone's one pass makes what any node does: what it keeps outlives the run anyway.

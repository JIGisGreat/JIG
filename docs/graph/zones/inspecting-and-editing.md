# Inspecting and editing zones

> Status: **Implemented**. `src/lib/graph/zones.ts`.

A zone's body runs many times, so the editor shows one pass at a time. This page covers choosing that pass, the events and progress a zone sends while it runs, and how zones are drawn, placed and edited in the node editor. Where these depart from Blender, and why, is in [Departures from Blender](README.md#departures-from-blender).

## Inspecting a pass

A body's nodes run many times, so what the editor shows for them is one pass's: the one the zone's **Inspection Index** picks, as in Blender.

- **Where it is.** It's in the Output node's sidebar Node tab (not State Output's: its body runs once), 0 by default. A pass past the last one run shows the last.
- **View state.** It's kept in the node's `ui` (`inspect`), so it never changes what a run gives. The engine sends only that pass's events ([below](#events-and-progress)).

What shows the inspected pass:

- **Previews and output previews** in a body show that pass's values. **Statuses** (run, cached, failed, skipped) show that pass's, dimming a route a switch didn't take in it. The compiler gives a body's plan the Previews and watched nodes that observe it, so its inspected pass sends them, and a Preview of the Input's outputs as the pass starts.
- **Run to Here** on a node in a body runs up to that node in the inspected pass and shows its outputs ([../execution/running.md](../execution/running.md#run-to-here)).
  - The zones around it run as one step each, with the node a root of its body, and their passes stop at the inspected one.
  - In a Repeat zone, the passes before it run whole, as they make its values. In a For Each zone only that pass runs, its results lists of that pass's alone.
  - In a zone inside another, the inner zone stops early only in the outer zone's inspected pass.
  - Ctrl+Shift+click's viewer on a Preview in a body does the same, and a watched node in a body shows the inspected pass.
- **Seeing another pass** takes a run, as the engine sends a body's values for the inspected pass only ([below](#events-and-progress)). With the cache, that run reuses every pass and costs little. Blender evaluates again as the index changes; JIG's runs are explicit.

## Events and progress

- **`zone_pass`** is sent as each pass starts, with `node` (the zone Output's path), `pass`, `passes` and `message` ("Pass 3 of 10"). `passes` is the list's length for a For Each, and Iterations for a Repeat: the most it runs when Continue is linked.
- **A body's node events** (`node_started`, `node_finished`, `node_error`, `preview`, `node_outputs`, `nodes_skipped`) carry `pass`. They're sent for the inspected pass only, and for a pass that fails. So a thousand passes of five nodes send a thousand `zone_pass` events, not ten thousand node events.
- **Which pass is sent.** The inspected pass's events are sent as they happen; a failed pass's are sent when it fails. In a Repeat zone, the last pass before the inspected one is held, and sent at the end only if Continue stopped the passes short of it. A For Each knows its passes from the list's length, so an index past them inspects the last.
- **Progress.** While the zone runs, the Output node shows the pass it's on and how many ("Pass 3 of 10", a bar above it). So does its instance, for a zone inside a group.
  - The run's summary takes `zone_pass` as the zone's progress, so the status bar and Notifications name the pass, and their node bar follows it.
  - In the run's count, a zone stands for its body's nodes, a zone inside it included: a zone of 20 counts for 20. They fill as its passes go: halfway through, 10 are done. So the run's bar is weighted by the work in each zone, and moves a step as each pass starts.
  - Its passes' nodes aren't counted one by one: the engine sends their events for the inspected pass only.
- **The activity log** ([architecture/logging.md](../../architecture/logging.md)) records the zone, and a line for each pass: its number, how it went and how long it took, so a slow or failed item can be found. Each node in a body is recorded in full only for the inspected pass and a pass that fails. So a thousand passes of five nodes log a thousand lines, not five thousand records.

## In the node editor

- **The region** is a tinted area behind the pair and its body: the rounded hull around their nodes, as Blender draws it.
  - It runs from the Input's middle to the Output's, so the pair sits across its edge, and what goes in and what comes out is outside it.
  - It's in the zone's colour (Preferences › Themes › Node Editor: Repeat Zone, For Each Zone and State Zone).
  - The editor works out what's in a zone from the links, as the engine does (`zones.ts`, the twin of `membership.py`). It only draws: errors are the engine's. So the region grows as nodes are linked in.
  - A nested zone's region is drawn over its outer one's, which leaves it a margin. Nodes in two zones neither inside the other are drawn in neither.
- **Placing.** The Add menu places the pair side by side with room between, both selected. Each Output's list starts with one item (`start`):
  - Repeat, with one state item, Value (Any), linked from Repeat Input to Repeat Output;
  - For Each, with one result, Result (Any), linked from Element;
  - State, with one state item, Value (Any), linked from State Input to State Output.
- **The pair moves as one thing.** Deleting, copying, duplicating and dissolving (Ctrl+X) either node takes both, with the links between them. A pasted Input pairs with the pasted Output. Make Group of part of a zone is refused, naming what to select too ([Groups and nesting](how-zones-run.md#groups-and-nesting)). Muting either node mutes the zone.
- **Items** are edited in either node's sidebar Node tab, as other item lists are, and kept on the Output. Both nodes show them, each an input and an output: a gathered result's output is a JSON list, or for an Image result an Image holding the list. Each node's empty socket adds one, as Group Input's does. A type changed or an item removed drops its values and links on both.
- **The saved state.** State Output's sidebar Node tab shows what the zone keeps, as List Zone State gives it:
  - each key's values by item (a value cut short has its whole in the tooltip; an item added since shows Starting Value), its Run Count and when it last ran;
  - the first 50 keys and how many more, fetched alone, so a zone with many keys sends only those.

  **Reset** beside a key forgets it, and the one beside Saved State forgets every key, asking first when there's more than one, as Reset Zone State does. Neither can be undone, as the state isn't the workflow's. The state is fetched as the node is selected, and again as each run's save or a reset is announced (`zone_state`), so it follows runs from anywhere.
- **An invalid link** out of a body is drawn red, as Blender draws it, and stays so the user can see what to fix.

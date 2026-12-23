# Execution

> Status: **Implemented.** How a workflow is compiled and run. The run API and events are in [architecture/api.md](../../architecture/api.md).

A **run** takes a workflow and works out its results. The engine first compiles the workflow: it fills in linked groups, flattens every group into one graph, and keeps only the nodes the Group Output needs. Then it runs those nodes, each as soon as what it needs is ready, and streams what happens to the editor.

Only what's linked toward the Group Output runs. Previews show values but never make a node run. A switch runs only the route it picks. Saving or sending anything happens only in nodes built to do it, linked in on purpose.

While a workflow is being built in the node editor, the cache keeps earlier results so only what changed runs again, and Live can run it again as it's edited. Every run goes through one queue, one at a time, with quick and light runs allowed ahead or alongside.

## Its pages

- [Running a workflow](running.md): the steps from the document to results, what the Group Output means, previews, Run to Here, and lazy inputs that run only the route a switch picks.
- [Caching and live runs](caching-and-live-runs.md): reusing results while building a workflow, clearing them, and running again as the workflow is edited.
- [Run queue](run-queue.md): one run at a time, batches, where a run came from, and how the next run is chosen.

The departures from Blender and the open questions are below.

## Departures from Blender

From [Live runs](caching-and-live-runs.md#live-runs).

| Blender | JIG | Why |
|---|---|---|
| Geometry and shader nodes always worked out again | Live, off by default, per area | A workflow can reach models, programs and files; live runs are for those built to be tuned, such as geometry and materials |

## Open questions

- **Runs that say what they touch.** Side-effect runs keep to the main slot ([Run priority](run-queue.md#run-priority), review Q3), so two of them wait for each other even when they touch different things. Later, runs could say what they touch (a path, a table) and be ordered only when they overlap.

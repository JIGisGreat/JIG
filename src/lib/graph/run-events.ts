/* What a run's event stream carries, and what the node editor keeps of it per node
   (`run.svelte.ts`). */

import type { CacheMode } from '#lib/app/engine.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { duration } from '#lib/app/when.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { engineText, type EngineMessage, type RunError } from '#lib/app/errors.ts';
import type { Issue } from './types.ts';



/** `held`: a live run stopped at a slow or side-effect node it would have had to run
    (docs/graph/execution/caching-and-live-runs.md#live-runs). */
export type RunStatus = 'idle' | 'starting' | 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'held';

export interface NodeRunState {
	/** `skipped`: in the run's required set, but on a route its lazy inputs left out. `held`:
	    slow or with side effects, and not run by a live run, which reuses its result once a Run
	    has cached it (docs/graph/execution/caching-and-live-runs.md#live-runs). */
	status: 'queued' | 'running' | 'done' | 'error' | 'skipped' | 'held';
	message?: string;
	duration_ms?: number;
	/** Done by reusing an earlier run's result
	 * (docs/graph/execution/caching-and-live-runs.md#caching). */
	cached?: boolean;
	/** Its result was put in the cache: the next run with the same inputs reuses it. */
	stored?: boolean;
}

/** Text a node streamed while running (docs/graph/nodes/writing-nodes.md#run-context), by
 * channel. */
export interface NodeStream {
	text: string;
	thinking: string;
}

export interface RunOptions {
	/** Root Group Input values by socket id; unset ones use their defaults. */
	inputs?: Record<string, unknown>;
	/** Evaluate up to this node (engine path) instead of the Group Output: a Preview, or any node
	    that runs (Run to Here, docs/graph/execution/running.md#run-to-here). */
	viewer?: string;
	/** Whether it reuses cached results, refreshes them, or leaves the cache out (the default,
	    as for runs started outside the node editor;
	    docs/graph/execution/caching-and-live-runs.md#caching). */
	cache?: CacheMode;
	/** How many runs to queue, each its own, the seeds moved for each (the node editor's count
	    by Run, docs/graph/execution/run-queue.md). */
	count?: number;
	/** A live run from this node editor area
	    (docs/graph/execution/caching-and-live-runs.md#live-runs): the newest of the area's replaces
	    the rest, it moves no seeds, and it says nothing as it starts or ends. */
	live?: string;
}

/** Long work's progress while it runs: a node's own, or a zone's passes
    (docs/graph/zones/inspecting-and-editing.md#events-and-progress), `pass` counting from 1. */
export interface NodeProgress {
	fraction: number | null;
	/** What it's doing: the engine's words with their message beside them, or a program's. */
	message?: string;
	said?: EngineMessage;
	pass?: { pass: number; passes: number };
}

/** A Seed node's new seed, and the input it goes in, which the engine names (rule 7). */
export interface MovedSeed {
	group: string;
	node: string;
	input: string;
	value: number;
}

export type RunEvent =
	| { type: 'run_started'; nodes: string[] }
	| { type: 'node_started'; node: string; node_type?: string; label?: string }
	| { type: 'node_finished'; node: string; duration_ms: number; cached?: boolean; stored?: boolean }
	| { type: 'node_outputs'; node: string; outputs: Record<string, unknown> }
	| { type: 'node_error'; node: string; message: string; said?: EngineMessage }
	| { type: 'node_held'; node: string }
	| { type: 'preview'; node: string; value: unknown }
	| { type: 'nodes_skipped'; nodes: string[]; through: string[] }
	| { type: 'node_stream'; node: string; channel: string; text: string }
	| { type: 'node_progress'; node: string; fraction: number | null; message?: string; said?: EngineMessage }
	| { type: 'zone_pass'; node: string; pass: number; passes: number; message: string; said?: EngineMessage }
	| { type: 'node_log'; node: string; level: string; message: string }
	| { type: 'result'; outputs: Record<string, unknown> }
	| { type: 'done'; status: RunStatus; duration_ms: number; error?: RunError };

/** The group instances an engine path is inside, outermost first. */
export function* groupsOf(path: string): Generator<string> {
	for (let i = path.indexOf('/'); i >= 0; i = path.indexOf('/', i + 1)) yield path.slice(0, i);
}

/** Tell whoever is watching how a run ended; Info has the details (and the results). */
export function toastDone(name: string, event: Extract<RunEvent, { type: 'done' }>): void {
	if (event.status === 'succeeded') toast.success(rpt('“{name}” finished in {time}', { name, time: duration(event.duration_ms) }), 3000);
	else if (event.status === 'cancelled') toast.info(rpt('“{name}” was cancelled', { name }), 3000);
	else toast.error(rpt('“{name}” failed: {error}', { name, error: event.error ? engineText(event.error.message, event.error.said) : rpt('unknown error') }), 8000);
}


/** What's said as runs start: `count` runs of workflow `name` (up to a node, for a viewer run),
    with `ahead` runs before them in the queue. */
export function started(name: string, viewer: boolean, count: number, ahead: number): string {
	const n = count - 1;
	if (ahead && count > 1)
		return viewer
			? rpt(['“{name}” up to a node is queued {n} time ({ahead} ahead)', '“{name}” up to a node is queued {n} times ({ahead} ahead)'], { name, n: count, ahead })
			: rpt(['“{name}” is queued {n} time ({ahead} ahead)', '“{name}” is queued {n} times ({ahead} ahead)'], { name, n: count, ahead });
	if (ahead) return viewer ? rpt('“{name}” up to a node is queued ({ahead} ahead)', { name, ahead }) : rpt('“{name}” is queued ({ahead} ahead)', { name, ahead });
	if (n)
		return viewer
			? rpt(['Running “{name}” up to a node, then {n} more…', 'Running “{name}” up to a node, then {n} more…'], { name, n })
			: rpt(['Running “{name}”, then {n} more…', 'Running “{name}”, then {n} more…'], { name, n });
	return viewer ? rpt('Running “{name}” up to a node…', { name }) : rpt('Running “{name}”…', { name });
}

/** A compile issue's text, translated (docs/architecture/i18n/engine.md#the-engines-messages). */
export function issueText(issue: Issue): string {
	return engineText(issue.message, issue.said);
}


/** What a group instance shows of the nodes that ran inside it: an error in any, else running
    while any is, done when all are, queued before any starts. */
export function instanceStatus(inner: NodeRunState[]): NodeRunState | undefined {
	if (!inner.length) return undefined;
	const error = inner.find((s) => s.status === 'error');
	if (error) return { status: 'error', message: rpt('Inside this group: {error}', { error: error.message }) };
	if (inner.some((s) => s.status === 'running')) return { status: 'running' };
	if (inner.every((s) => s.status === 'done')) {
		return {
			status: 'done',
			duration_ms: inner.reduce((t, s) => t + (s.duration_ms ?? 0), 0),
			...(inner.every((s) => s.cached) ? { cached: true } : {}),
			...(inner.every((s) => s.cached || s.stored) && inner.some((s) => s.stored) ? { stored: true } : {})
		};
	}
	return inner.some((s) => s.status === 'done') ? { status: 'running' } : { status: 'queued' };
}

/** What a refused run says: the first error, and how many more there were; nothing when none. */
export function refusal(issues: Issue[]): string | undefined {
	const errors = issues.filter((i) => i.severity === 'error');
	if (!errors.length) return undefined;
	const error = issueText(errors[0]);
	const n = errors.length - 1;
	return n ? rpt(['Can\'t run: {error} (and {n} more)', 'Can\'t run: {error} (and {n} more)'], { error, n }) : rpt('Can\'t run: {error}', { error });
}

/* A run in the queue, as the engine's `/api/events` socket gives it (`engine.svelte.ts`,
   which re-exports these). */

import type { RunSource } from './run-source.ts';
import type { EngineMessage, RunError } from './errors.ts';

/** `reuse` cached results, `refresh` them (run everything, store the new ones), or leave the
    cache out (`off`, every run started outside the node editor). */
export type CacheMode = 'reuse' | 'refresh' | 'off';

export type QueueStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';

export interface QueueRun {
	id: string;
	workflow: { id: string | null; name: string };
	status: QueueStatus;
	viewer: boolean;
	/** Only node editor runs use the cache (docs/graph/execution/caching-and-live-runs.md#caching). */
	cache: CacheMode;
	queued_at: number;
	started_at: number | null;
	duration_ms: number | null;
	/** Nodes, a zone counting as its body's
	    (docs/graph/zones/inspecting-and-editing.md#events-and-progress), and `progress` from 0 to 1,
	    the running nodes' included. */
	total: number;
	done: number;
	progress: number;
	cached: number;
	/** The node running now, with its progress if it reports any, and a zone's pass from 1. */
	current: { node: string; node_type?: string; label: string; fraction: number | null; message?: string; said?: EngineMessage | null; pass?: number } | null;
	error?: RunError;
	source?: RunSource;
	/** Its turn in the queue (docs/graph/execution/run-queue.md#run-priority). */
	class?: 'interactive' | 'background';
	/** Nothing slow in it: it may run beside a slow run. */
	light?: boolean;
	/** The slot it holds while it runs: the main one, or a light one beside it. */
	slot?: 'main' | 'light' | null;
	/** Why it went before older runs: "needed by …", "has waited 5 min", "quick", "moved up". */
	reason?: string;
	reason_said?: EngineMessage;
	/** Shared by the runs one Run queued together (a Runs count), for Cancel All. */
	batch?: string;
	/** What it's waiting for, having lent its turn: a run's id, `approval`, or `time` (Wait For). */
	waiting_for?: string;
}

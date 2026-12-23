/* What `RunState` (./run.svelte.ts) asks the engine: a run added to its queue (`POST /api/run`,
   docs/architecture/api.md) and cached results forgotten (`DELETE /api/cache`). */

import { clientHeaders, report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import type { MovedSeed } from './run-events.ts';
import type { Issue } from './types.ts';

/** The engine's answer to a run asked for. */
export interface Started {
	ok: boolean;
	run?: string;
	runs?: string[];
	issues: Issue[];
	seeds?: MovedSeed[];
}

async function send<T>(path: string, init: RequestInit): Promise<T> {
	const r = await fetch(path, init);
	if (!r.ok) throw new Error(`engine responded ${r.status}`);
	return r.json();
}

/** Add a run to the queue; throws when the engine can't be asked. */
export function postRun(body: Record<string, unknown>): Promise<Started> {
	return send('/api/run', {
		method: 'POST',
		headers: { 'content-type': 'application/json', ...clientHeaders },
		body: JSON.stringify(body)
	});
}

/** Forget cached results as `query` says; how many were, or null, reported, when they weren't. */
export async function forgetResults(query: URLSearchParams | string): Promise<number | null> {
	try {
		return (await send<{ cleared: number }>(`/api/cache?${query}`, { method: 'DELETE', headers: clientHeaders })).cleared;
	} catch (e) {
		report('error', rpt('The cache wasn\'t cleared: {error}', { error: message(e) }));
		return null;
	}
}

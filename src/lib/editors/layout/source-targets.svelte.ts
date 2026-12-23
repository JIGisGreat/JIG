/* What data sources and workflow forms run, as the engine's targets say (`GET /api/targets/<key>`):
   their inputs, outputs and inputs' hints (a menu's options). A saved source's comes with Get
   Layout, a placed workflow's with Get Dashboard; one the engine hasn't given (a draft's, or a
   widget listed without them, as a dashboard places it) is asked for. Every key read is asked
   again when a workflow is saved, as a menu's options may have changed, the one given kept
   until the new one comes. */

import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import type { FormTarget } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { coalesced } from '#lib/utils/coalesced.ts';
import { sourceKey, type DataSource } from './layout-types.ts';

const targets = $state<Record<string, FormTarget>>({});
const asking = new Map<string, Promise<void>>();
/** Every key read this session, asked again after a workflow's saved. */
const seen = new Set<string>();

function ask(key: string): Promise<void> {
	let asked = asking.get(key);
	if (asked) return asked;
	asked = engineCall<FormTarget>('GET', `/api/targets/${encodeURIComponent(key)}`).then((got) => {
		asking.delete(key);
		if (got) targets[key] = got;
	});
	asking.set(key, asked);
	return asked;
}

/** A key's target: the one asked for since a change, else `saved`'s (or `given`), else the one
    asked for now, which comes later. */
export function targetOf(key: string, saved?: Map<string, FormTarget | undefined>, given?: FormTarget): FormTarget | undefined {
	if (!key) return undefined;
	seen.add(key);
	const found = targets[key] ?? saved?.get(key) ?? given;
	if (found || asking.has(key)) return found;
	void ask(key);
	return undefined;
}

/** A data source's target: its key's as asked since a change, else the one it came with. */
export const sourceTarget = (s: DataSource): FormTarget | undefined => targetOf(sourceKey(s), undefined, s.target);

const askAgain = coalesced(async () => {
	await Promise.all([...seen].map(ask));
});

// A workflow saved (here, by a node or on disk) may have changed a menu's options or the inputs.
onDataChange((c) => {
	if ((c.what === 'workflow' || c.what === '*') && seen.size) void askAgain();
});

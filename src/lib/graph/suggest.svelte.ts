/* Suggested values for text inputs (docs/graph/nodes/input-widgets.md#suggested-values), fetched
   from the engine on demand. Each source's last list is kept for every widget using it, so a field
   can show a value's label (a prompt's name rather than its key) with one request per source, not
   one per node; a change to the user's data drops them, and they're fetched again when next wanted.
   A source that takes another input's value (`suggest_by`, a Profile's Model) is kept per value. */

import { onDataChange } from '#lib/app/engine.svelte.ts';
import { failure, type KeptError } from '#lib/app/errors.ts';
import { inputValue } from './sockets.ts';
import type { GraphNodeData, ResolvedSocket, Suggestion } from './types.ts';

export interface SuggestResult extends KeptError {
	items: Suggestion[];
}

/** The last list fetched from each source, by the source and the value it was given. */
const known = $state<Record<string, Suggestion[]>>({});
const pending = new Map<string, Promise<SuggestResult>>();

const keyOf = (source: string, by?: string) => (by === undefined ? source : `${source}\n${by}`);

export async function fetchSuggestions(source: string, by?: string): Promise<SuggestResult> {
	let result: SuggestResult;
	const q = by === undefined ? '' : `?by=${encodeURIComponent(by)}`;
	try {
		const res = await fetch(`/api/suggest/${encodeURIComponent(source)}${q}`);
		result = res.ok ? await res.json() : { items: [], error: (await failure(res)).message };
	} catch (e) {
		result = { items: [], error: e instanceof Error ? e.message : String(e) };
	}
	if (!result.error) known[keyOf(source, by)] = result.items;
	return result;
}

/** A source's suggestions as last fetched, fetching them once if they haven't been. Reactive:
    read in an effect or a derived, it follows a refetch. */
export function knownSuggestions(source: string, by?: string): Suggestion[] {
	const key = keyOf(source, by);
	const items = known[key];
	if (!items && !pending.has(key)) {
		const p = fetchSuggestions(source, by).finally(() => pending.delete(key));
		pending.set(key, p);
	}
	return items ?? [];
}

/** The value an input's source is given (`suggest_by`): the other input's, while it isn't
    linked; undefined when the source takes none, or that input is linked. */
export function suggestBy(
	data: GraphNodeData,
	socket: ResolvedSocket,
	inputs: ResolvedSocket[],
	linked: (handle: string) => boolean
): string | undefined {
	const by = socket.input?.suggest_by;
	const other = by ? inputs.find((s) => s.id === by) : undefined;
	if (!other || linked(other.handle)) return undefined;
	return String(inputValue(data, other) ?? '');
}

onDataChange(() => {
	for (const source of Object.keys(known)) delete known[source];
});

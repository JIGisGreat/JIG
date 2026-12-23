/* What tells a record from the others beside its id: its name or title (or its `data`'s, as JIG's
   events and contacts keep theirs), else its first field of text. Relate…'s records are labelled
   by it, and the Graph view's points. */

import { short, type DbRecord } from './database.svelte.ts';

const NAMES = ['name', 'title', 'label', 'text'];

export function nameOf(r: DbRecord | null | undefined): string | undefined {
	if (!r) return undefined;
	const text = Object.keys(r).filter((k) => k !== 'id' && typeof r[k] === 'string' && !r.$kinds?.[k]);
	const data = r.data && typeof r.data === 'object' && !Array.isArray(r.data) ? (r.data as Record<string, unknown>) : {};
	const k = NAMES.find((n) => text.includes(n));
	const inner = NAMES.find((n) => typeof data[n] === 'string' && data[n]);
	if (!k && inner) return short(data[inner]);
	const first = k ?? text[0];
	return first ? short(r[first]) : undefined;
}

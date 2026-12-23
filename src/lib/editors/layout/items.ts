/* One for each item (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item): which
   of a widget's parameters an item of a Repeat's list sets, by name. Kept without runes or the
   page, so it's tested beside it (items.test.ts). */

/** A parameter, as far as matching an item's fields needs. */
export interface Named {
	id: string;
	name: string;
}

/** A field's name as it's matched: case, spaces, `_` and `-` aside, so `Image URL` is `image_url`. */
const norm = (s: string) => s.toLowerCase().replace(/[\s_-]+/g, '');

/** What an item sets, by parameter id, not yet converted: an object's fields set the parameters of
    the same id, or name; anything else (a list of names) sets the first parameter. A parameter
    the item doesn't name isn't in it. */
export function fieldsOf(item: unknown, params: readonly Named[]): Record<string, unknown> {
	if (item === undefined || item === null) return {};
	if (typeof item !== 'object' || Array.isArray(item)) return params.length ? { [params[0].id]: item } : {};
	const rec = item as Record<string, unknown>;
	const keys = new Map<string, string>();
	for (const k of Object.keys(rec)) if (!keys.has(norm(k))) keys.set(norm(k), k);
	const out: Record<string, unknown> = {};
	for (const p of params) {
		const k = Object.hasOwn(rec, p.id) ? p.id : (keys.get(norm(p.id)) ?? keys.get(norm(p.name)));
		if (k !== undefined) out[p.id] = rec[k];
	}
	return out;
}

/** What an item binding shows (`{ kind: 'item', field }`, a component a Repeat repeats): the
    item's field of that name, matched as a parameter is, or with none the item itself. A field
    an item doesn't have, or an item that isn't an object, gives nothing. */
export function fieldOf(item: unknown, field: string | undefined): unknown {
	if (!field) return item;
	if (item === null || typeof item !== 'object' || Array.isArray(item)) return undefined;
	const rec = item as Record<string, unknown>;
	if (Object.hasOwn(rec, field)) return rec[field];
	const k = Object.keys(rec).find((x) => norm(x) === norm(field));
	return k === undefined ? undefined : rec[k];
}

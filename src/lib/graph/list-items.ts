/* A List's items (docs/editors/layout-editor/interface-and-bindings.md#list-parameters) as its
   widget edits them: text, or records of named fields, each read by its name as a component reads
   an item's (case, spaces, `_` and `-` aside), and its other fields kept. Without runes or the
   page, so it's tested beside it (list-items.test.ts). `asList` is the engine's `coercion.to_list`.
   */

/** A field of a List's items: its name, the key its value is kept under, and what it holds, which
    says how it's edited. */
export interface ListItemField {
	name: string;
	kind?: 'text' | 'link' | 'picture' | 'icon';
	/** Its label, when its name is a key not shown (a Link List's `label`). */
	label?: string;
}

export const FIELD_KINDS = ['text', 'link', 'picture', 'icon'] as const;

const plain = (x: string) => x.replace(/[\s_-]+/g, '').toLowerCase();

/** Any value as a List: a list as it is; text holding a JSON list that list, other text its
    lines, empty ones left out; nothing an empty list; anything else a list of it alone. */
export function asList(value: unknown): unknown[] {
	if (Array.isArray(value)) return value;
	if (value === null || value === undefined) return [];
	if (typeof value === 'string') {
		const text = value.trim();
		if (text.startsWith('[')) {
			try {
				const parsed: unknown = JSON.parse(text);
				if (Array.isArray(parsed)) return parsed;
			} catch {
				/* its lines, then */
			}
		}
		return value.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
	}
	return [value];
}

const isRecord = (x: unknown): x is Record<string, unknown> => x !== null && typeof x === 'object' && !Array.isArray(x);

/** The key a record keeps a field under: its own name, or one that matches it. */
function keyOf(item: Record<string, unknown>, name: string): string | undefined {
	if (name in item) return name;
	const want = plain(name);
	return Object.keys(item).find((k) => plain(k) === want);
}

/** A field's value as text; a text item's, itself, read as its first field. */
export function fieldOf(item: unknown, name: string, first = false): string {
	if (!isRecord(item)) return first && item !== null && item !== undefined ? String(item) : '';
	const k = keyOf(item, name);
	const v = k === undefined ? undefined : item[k];
	return v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v);
}

/** The item with one field set, under the key it had; text becomes a record of its first field. */
export function withField(item: unknown, fields: ListItemField[], name: string, value: string): Record<string, unknown> {
	const rec: Record<string, unknown> = isRecord(item) ? { ...item } : item === null || item === undefined || !fields.length ? {} : { [fields[0].name]: String(item) };
	rec[keyOf(rec, name) ?? name] = value;
	return rec;
}

/** What an item's row shows: its text, or its first field with a value. */
export function rowText(item: unknown, fields: ListItemField[]): string {
	if (!fields.length || !isRecord(item)) return item === null || item === undefined ? '' : isRecord(item) ? JSON.stringify(item) : String(item);
	for (const f of fields) {
		const v = fieldOf(item, f.name);
		if (v) return v;
	}
	return '';
}

/** A new item, named `name` in its first field (text, for a list of text). */
export function newItem(fields: ListItemField[], name: string): unknown {
	if (!fields.length) return name;
	return Object.fromEntries(fields.map((f, i) => [f.name, i === 0 ? name : '']));
}

/** The list with one item replaced. */
export const replaced = <T>(items: T[], i: number, item: T): T[] => items.map((x, j) => (j === i ? item : x));

/** The rows with one moved by `by` places, kept inside the list. */
export function moved<T>(rows: T[], i: number, by: number): T[] {
	const to = Math.max(0, Math.min(rows.length - 1, i + by));
	if (to === i) return rows;
	const out = [...rows];
	const [row] = out.splice(i, 1);
	out.splice(to, 0, row);
	return out;
}

/** A list's records with a field renamed, each keeping its value under the new name; one with
    the new name already keeps both, its new one read (the engine's `item_fields.renamed_record`,
    docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field). */
export function renamedField(value: unknown, from: string, to: string): unknown {
	if (!Array.isArray(value)) return value;
	return value.map((item) => {
		if (!isRecord(item)) return item;
		const k = keyOf(item, from);
		if (k === undefined || k === to) return item;
		if (plain(from) !== plain(to) && keyOf(item, to) !== undefined) return item;
		return Object.fromEntries(Object.entries(item).map(([key, v]) => [key === k ? to : key, v]));
	});
}

/** What an Item binding's rename reads of a component: enough of a layout's component for
    `renamedItemBindings`, which keeps the rest of it. */
interface Bound {
	id: string;
	type: string;
	parent: string | null;
	props: Record<string, { kind: string; field?: string; param?: string }>;
	params?: Record<string, { kind: string; field?: string; param?: string }>;
}

/** The components with their Item bindings of the field `from` named `to`
    (docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field): the twin of the
    engine's `_item_bindings`. An Item binding reads the nearest Repeat above its component, so only
    one whose nearest Repeat has its Items bound to one of the parameters `mine` (by id) is renamed;
    one inside a Repeat over another list, or already named `to`, is left. Matched as a component
    reads a field (case, spaces, `_` and `-` aside). The list itself when nothing changes; else a
    copy, the components that changed copied too. Walked with loops, each Repeat's answer kept. The
    cases are `item-bindings-cases.json`, the engine's too. */
export function renamedItemBindings<C extends Bound>(components: C[], mine: ReadonlySet<string>, from: string, to: string): C[] {
	const byId = new Map(components.map((c) => [c.id, c]));
	const ours = new Set(components.filter((c) => c.type === 'repeat' && c.props.items?.kind === 'param' && mine.has(c.props.items.param ?? '')).map((c) => c.id));
	if (!ours.size) return components;
	const near = new Map<string, boolean>();
	const reads = (c: C): boolean => {
		const seen: string[] = [];
		let at = c.parent;
		let got = false;
		while (at !== null && byId.has(at)) {
			const known = near.get(at);
			if (known !== undefined) {
				got = known;
				break;
			}
			seen.push(at);
			const up = byId.get(at)!;
			if (up.type === 'repeat') {
				got = ours.has(at);
				break;
			}
			at = up.parent;
		}
		for (const k of seen) near.set(k, got);
		return got;
	};
	const want = plain(from);
	const hit = (b: { kind: string; field?: string }) => b.kind === 'item' && !!b.field && b.field !== to && plain(b.field) === want;
	let changed = false;
	const out = components.map((c) => {
		const named = (bound: Bound['props'] | undefined) => (bound && Object.values(bound).some(hit) ? true : false);
		if (!(named(c.props) || named(c.params)) || !reads(c)) return c;
		changed = true;
		const set = (bound: Bound['props']) => Object.fromEntries(Object.entries(bound).map(([k, b]) => [k, hit(b) ? { ...b, field: to } : b]));
		return { ...c, props: set(c.props), ...(c.params ? { params: set(c.params) } : {}) };
	});
	return changed ? out : components;
}

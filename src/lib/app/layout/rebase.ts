/* A change this tab made to the layout, put again on top of one another tab or an agent saved
   since (docs/editors/window/saving-and-undo.md#saving): what this tab changed since the layout
   it last read or wrote (`base`) is worked out as edits, and those are made to the newer one, so
   neither tab's change is lost. Where both changed the same value, this tab's wins; an edit to
   something the other removed, or to an area that's now another (split, replaced), is dropped.
   Lists of objects with ids (workspaces, a canvas's windows and notes) are matched by id, each
   one's change kept apart; any other list is a value. Walked with stacks: a layout nests deep. */

type Obj = Record<string, unknown>;

/** A step down: an object's key (`was`, the id the object it reaches had, if it had one), or a
    list's item by its id. */
type Step = { key: string; was?: string } | { id: string };

type Edit =
	| { path: Step[]; set: unknown }
	| { path: Step[]; remove: true }
	| { path: Step[]; insert: Obj; after: string | null }
	| { path: Step[]; order: string[] };

const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const idOf = (v: unknown) => (isObj(v) && typeof v.id === 'string' ? v.id : undefined);
const same = (a: unknown, b: unknown) => a === b || JSON.stringify(a) === JSON.stringify(b);

/** The items' ids, when every item is an object with an id of its own. */
function ids(list: unknown[]): string[] | null {
	const out = list.map(idOf);
	return out.every((i) => i !== undefined) && new Set(out).size === out.length ? (out as string[]) : null;
}

/** What `ours` changed of `base`, as edits. */
export function edits(base: unknown, ours: unknown): Edit[] {
	const out: Edit[] = [];
	const stack: [unknown, unknown, Step[]][] = [[base, ours, []]];
	while (stack.length) {
		const [b, o, path] = stack.pop()!;
		if (b === o) continue;
		if (isObj(b) && isObj(o) && idOf(b) === idOf(o)) {
			for (const k of Object.keys(b)) if (!(k in o)) out.push({ path: [...path, { key: k }], remove: true });
			for (const [k, v] of Object.entries(o)) {
				const step: Step = { key: k, was: idOf(b[k]) };
				if (k in b) stack.push([b[k], v, [...path, step]]);
				else out.push({ path: [...path, step], set: v });
			}
			continue;
		}
		const bIds = Array.isArray(b) ? ids(b) : null;
		const oIds = Array.isArray(o) ? ids(o) : null;
		if (bIds && oIds && (bIds.length || oIds.length)) {
			const bList = b as Obj[];
			const oList = o as Obj[];
			for (const id of bIds) if (!oIds.includes(id)) out.push({ path: [...path, { id }], remove: true });
			oIds.forEach((id, i) => {
				const at = bIds.indexOf(id);
				if (at < 0) out.push({ path, insert: oList[i], after: i ? oIds[i - 1] : null });
				else stack.push([bList[at], oList[i], [...path, { id }]]);
			});
			const kept = oIds.filter((id) => bIds.includes(id));
			if (kept.join('\n') !== bIds.filter((id) => oIds.includes(id)).join('\n')) out.push({ path, order: kept });
			continue;
		}
		if (!same(b, o)) out.push({ path, set: o });
	}
	return out;
}

/** What `path` leads to in `doc`, or undefined when it's gone. */
function follow(doc: unknown, path: Step[]): unknown {
	let at = doc;
	for (const step of path) {
		at = reach(at, step);
		if (at === undefined) return undefined;
	}
	return at;
}

function reach(at: unknown, step: Step): unknown {
	if ('id' in step) return Array.isArray(at) ? at.find((x) => idOf(x) === step.id) : undefined;
	if (!isObj(at)) return undefined;
	const next = at[step.key];
	// Another thing in its place (an area split or replaced): what was changed in it is gone.
	return step.was !== undefined && idOf(next) !== step.was ? undefined : next;
}

/** `theirs` with `list` made: each edit that still has its place. `theirs` isn't changed. */
export function applyEdits(theirs: unknown, list: Edit[]): unknown {
	let root: unknown = structuredClone(theirs);
	for (const e of list) {
		if (!e.path.length && 'set' in e) {
			root = structuredClone(e.set);
			continue;
		}
		if ('insert' in e || 'order' in e) {
			const into = follow(root, e.path);
			if (Array.isArray(into)) {
				if ('insert' in e) insert(into, e.insert, e.after);
				else reorder(into, e.order);
			}
			continue;
		}
		const parent = follow(root, e.path.slice(0, -1));
		const last = e.path.at(-1)!;
		if ('id' in last) {
			if (!Array.isArray(parent)) continue;
			const i = parent.findIndex((x) => idOf(x) === last.id);
			if (i >= 0 && 'remove' in e) parent.splice(i, 1);
			else if (i >= 0 && 'set' in e) parent[i] = structuredClone(e.set);
		} else if (isObj(parent)) {
			if ('remove' in e) delete parent[last.key];
			else if ('set' in e) parent[last.key] = structuredClone(e.set);
		}
	}
	return root;
}

function insert(list: unknown[], item: Obj, after: string | null): void {
	if (list.some((x) => idOf(x) === item.id)) return;
	const at = after === null ? 0 : list.findIndex((x) => idOf(x) === after) + 1;
	list.splice(at > 0 || after === null ? at : list.length, 0, structuredClone(item));
}

/** The items `order` names put in its order, in the places those items have; the rest stay. */
function reorder(list: unknown[], order: string[]): void {
	const places = list.flatMap((x, i) => (order.includes(idOf(x) ?? '') ? [i] : []));
	const items = order.map((id) => list.find((x) => idOf(x) === id)).filter((x) => x !== undefined);
	places.forEach((p, n) => (list[p] = items[n]));
}

/** `ours`, a change made over `base`, made again over `theirs`. */
export const rebaseLayout = (base: unknown, ours: unknown, theirs: unknown): unknown => applyEdits(theirs, edits(base, ours));

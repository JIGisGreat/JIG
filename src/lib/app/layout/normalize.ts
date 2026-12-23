/* A saved layout read as far as it can be (docs/editors/window/workspaces.md#a-layout-that-cant-be-read):
   what's malformed is mended or dropped so the window loads, rather than a part of it throwing
   as it's drawn. A hand-edited file, a newer JIG's import and a half-finished write all reach
   here. Plain data in, plain data out, with no page or runes, so `npm run test:editor` runs it.
   Trees are walked with a stack: nothing here caps how deep a layout nests. */

type Rec = Record<string, unknown>;

const isRec = (v: unknown): v is Rec => typeof v === 'object' && v !== null && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

export interface Normalized {
	/** The layout, ready to load: its workspaces mended, the ones past mending dropped. */
	layout: Rec & { workspaces: Rec[]; active: string };
	/** Anything was mended or dropped, so the file as it was is worth keeping. */
	repaired: boolean;
}

/** `raw` as a layout the window can load, or null when none of it can be: not an object, a
    version this JIG doesn't read (a newer one's), or no workspace left. `known` is the editor
    types there are, and `fresh` makes an id. */
export function normalizeLayout(raw: unknown, known: ReadonlySet<string>, fresh: (prefix: string) => string): Normalized | null {
	if (!isRec(raw) || raw.version !== 1 || !Array.isArray(raw.workspaces)) return null;
	let repaired = false;
	const mended = () => void (repaired = true);
	const ids = new Set<string>();
	// An id once: a second one with the same is given a new, as ids are what areas are found and keyed by.
	const unique = (item: Rec, prefix: string) => {
		if (typeof item.id !== 'string' || !item.id || ids.has(item.id)) {
			if (item.id !== undefined) mended();
			item.id = fresh(prefix);
		}
		ids.add(item.id as string);
	};

	const tree = (root: unknown): Rec | null => {
		if (!isRec(root)) return null;
		const done = new Map<Rec, Rec | null>();
		const stack: Rec[] = [root];
		while (stack.length) {
			const n = stack[stack.length - 1];
			if (n.kind === 'split') {
				const pending = [n.a, n.b].filter((k): k is Rec => isRec(k) && !done.has(k));
				if (pending.length) {
					stack.push(...pending);
					continue;
				}
				stack.pop();
				const a = isRec(n.a) ? done.get(n.a) : null;
				const b = isRec(n.b) ? done.get(n.b) : null;
				if (!a || !b) mended(); // a split with one part keeps that part
				const only = a ?? b ?? null;
				if (!a || !b) done.set(n, only);
				else {
					unique(n, 's');
					if (n.dir !== 'row' && n.dir !== 'column') (n.dir = 'row'), mended();
					if (!finite(n.ratio) || n.ratio <= 0 || n.ratio >= 1) (n.ratio = 0.5), mended();
					n.a = a;
					n.b = b;
					done.set(n, n);
				}
			} else {
				stack.pop();
				done.set(n, n.kind === 'area' ? leaf(n) : null);
				if (n.kind !== 'area') mended();
			}
		}
		return done.get(root) ?? null;
	};

	const leaf = (n: Rec): Rec => {
		unique(n, 'a');
		// An editor this JIG hasn't (a newer one's) shows as Info, its state kept in `spaces`.
		if (typeof n.type !== 'string' || !known.has(n.type)) (n.type = 'info'), mended();
		if (!isRec(n.spaces)) (n.spaces = {}), mended();
		if (n.settings !== undefined && !isRec(n.settings)) delete n.settings, mended();
		if (n.back !== undefined) {
			const back = Array.isArray(n.back) ? n.back.filter((b) => isRec(b) && typeof b.type === 'string' && known.has(b.type)) : [];
			if (!Array.isArray(n.back) || back.length !== n.back.length) mended();
			n.back = back;
		}
		return n;
	};

	const inArea = (root: unknown, id: unknown): boolean => {
		const stack = [root];
		while (stack.length) {
			const n = stack.pop();
			if (!isRec(n)) continue;
			if (n.id === id) return true;
			stack.push(n.a, n.b);
		}
		return false;
	};

	const canvas = (c: unknown): Rec | null => {
		if (!isRec(c) || !Array.isArray(c.windows)) return null;
		const windows: Rec[] = [];
		for (const w of c.windows) {
			const root = isRec(w) ? tree(w.root) : null;
			if (!isRec(w) || !root || !finite(w.x) || !finite(w.y) || !finite(w.w) || !finite(w.h)) {
				mended();
				continue;
			}
			unique(w, 'win');
			w.root = root;
			windows.push(w);
		}
		c.windows = windows;
		const view = isRec(c.view) ? c.view : null;
		if (!view || !finite(view.x) || !finite(view.y) || !finite(view.zoom) || view.zoom <= 0) (c.view = { x: 0, y: 0, zoom: 1 }), mended();
		if (c.notes !== undefined) {
			const notes = Array.isArray(c.notes) ? c.notes.filter((n): n is Rec => isRec(n) && finite(n.x) && finite(n.y) && finite(n.w) && finite(n.h) && typeof n.text === 'string') : [];
			if (!Array.isArray(c.notes) || notes.length !== c.notes.length) mended();
			for (const n of notes) unique(n, 'n');
			c.notes = notes;
		}
		if (c.order !== undefined && (!Array.isArray(c.order) || c.order.some((x) => typeof x !== 'string'))) delete c.order, mended();
		if (c.area !== undefined && !isRec(c.area)) delete c.area, mended();
		if (c.strokes !== undefined && !Array.isArray(c.strokes)) delete c.strokes, mended();
		if (typeof c.maximized === 'string' && !windows.some((w) => w.id === c.maximized)) (c.maximized = null), mended();
		return c;
	};

	const workspaces: Rec[] = [];
	for (const w of raw.workspaces) {
		if (!isRec(w)) {
			mended();
			continue;
		}
		unique(w, 'w');
		if (typeof w.name !== 'string' || !w.name) (w.name = 'Workspace'), mended();
		const root = w.root !== undefined ? tree(w.root) : null;
		const plane = w.canvas !== undefined ? canvas(w.canvas) : null;
		if (plane) {
			delete w.root;
			w.canvas = plane;
		} else {
			delete w.canvas;
			// Nothing to draw leaves a grey window with no way to add an area: an Info editor does.
			if (!root) mended();
			w.root = root ?? { kind: 'area', id: fresh('a'), type: 'info', spaces: {} };
			ids.add(String((w.root as Rec).id));
		}
		if (w.maximized != null && (typeof w.maximized !== 'string' || !w.root || !inArea(w.root, w.maximized))) (w.maximized = null), mended();
		workspaces.push(w);
	}
	if (!workspaces.length) return null;
	if (typeof raw.active !== 'string' || !workspaces.some((w) => w.id === raw.active)) {
		// Not an error in the file when it's only missing, as a layout from before there were tabs.
		if (raw.active !== undefined) mended();
		raw.active = workspaces[0].id;
	}
	raw.workspaces = workspaces;
	return { layout: raw as Normalized['layout'], repaired };
}

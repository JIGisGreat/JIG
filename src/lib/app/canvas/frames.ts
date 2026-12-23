/* Frames on a canvas (docs/editors/window/canvas-items.md#frames-on-a-canvas), as the Node Editor's
   are (docs/graph/model.md#node-display): each window, note and frame names the frame it's in, a
   frame with anything in it always fits round it, and moving a frame moves what's in it. One
   naming a frame that's gone is in none. Walks keep to loops, so frames nest to any depth. */

export interface Boxed {
	id: string;
	x: number;
	y: number;
	w: number;
	h: number;
	/** The frame it's in. */
	frame?: string;
}

type Rect = { x: number; y: number; w: number; h: number };

/** `a` lies wholly inside `b`. */
export const within = (a: Rect, b: Rect): boolean => a.x >= b.x && a.y >= b.y && a.x + a.w <= b.x + b.w && a.y + a.h <= b.y + b.h;

/** The frame each frame is in, when that's a frame. */
const parents = (frames: Boxed[]): Map<string, string> => {
	const ids = new Set(frames.map((f) => f.id));
	return new Map(frames.flatMap((f): [string, string][] => (f.frame && ids.has(f.frame) && f.frame !== f.id ? [[f.id, f.frame]] : [])));
};

/** The frames `id` is in, innermost first: `parent` from `parents`, a loop stopped. */
function ancestors(id: string | undefined, parent: Map<string, string>): string[] {
	const out: string[] = [];
	for (let p = id; p && !out.includes(p); p = parent.get(p)) out.push(p);
	return out;
}

/** The frame an item is in, when it's one of `frames`. */
const frameOf = (x: Boxed, ids: Set<string>): string | undefined => (x.frame && x.frame !== x.id && ids.has(x.frame) ? x.frame : undefined);

/** What `ids` take with them when moved: they, and what's in each frame among them, a frame
    inside one and what that holds too. */
export function withContents(ids: string[], items: Boxed[], frames: Boxed[]): Set<string> {
	const frameIds = new Set(frames.map((f) => f.id));
	const inside = new Map<string, string[]>();
	for (const x of items) {
		const f = frameOf(x, frameIds);
		if (f) inside.set(f, [...(inside.get(f) ?? []), x.id]);
	}
	const out = new Set(ids);
	const stack = [...ids];
	while (stack.length) {
		for (const id of inside.get(stack.pop()!) ?? []) {
			if (!out.has(id)) {
				out.add(id);
				stack.push(id);
			}
		}
	}
	return out;
}

/** Each frame with anything in it fitted round it, `pad` clear, inner frames first; an empty
    frame keeps its size. Only the frames whose box changes. */
export function fitted(frames: Boxed[], items: Boxed[], pad: number): Map<string, Rect> {
	const ids = new Set(frames.map((f) => f.id));
	const parent = parents(frames);
	const inside = new Map<string, Boxed[]>();
	for (const x of items) {
		const f = frameOf(x, ids);
		if (f) inside.set(f, [...(inside.get(f) ?? []), x]);
	}
	const rects = new Map<string, Rect>();
	const out = new Map<string, Rect>();
	const deepest = frames.map((f) => ({ f, depth: ancestors(f.id, parent).length })).sort((a, b) => b.depth - a.depth);
	for (const { f } of deepest) {
		const members = inside.get(f.id);
		if (!members?.length) continue;
		const r = around(members.map((m) => ({ ...m, ...rects.get(m.id) })), pad);
		rects.set(f.id, r);
		if (r.x !== f.x || r.y !== f.y || r.w !== f.w || r.h !== f.h) out.set(f.id, r);
	}
	return out;
}

/** Where each item let go after a move joins, as the Node Editor's do: the innermost frame not
    being moved whose box holds its middle. Only into a frame inside the one it's in, since a frame
    grows to keep what's in it: one is taken out with Remove from Frame. Frames join none. */
export function joins(moved: Boxed[], frames: Boxed[], moving: Set<string>): Map<string, string> {
	const ids = new Set(frames.map((f) => f.id));
	const parent = parents(frames);
	const targets = frames.filter((f) => !moving.has(f.id));
	const out = new Map<string, string>();
	for (const x of moved) {
		const now = frameOf(x, ids);
		if (ids.has(x.id) || (now && moving.has(now))) continue;
		const cx = x.x + x.w / 2;
		const cy = x.y + x.h / 2;
		const target = targets
			.filter((f) => cx >= f.x && cx <= f.x + f.w && cy >= f.y && cy <= f.y + f.h)
			.sort((a, b) => ancestors(b.id, parent).length - ancestors(a.id, parent).length)[0];
		if (target && target.id !== now && (!now || ancestors(target.id, parent).includes(now))) out.set(x.id, target.id);
	}
	return out;
}

/** A frame in `frameTree`, with the frames inside it. */
export interface FrameEntry {
	id: string;
	label: string;
	children: FrameEntry[];
}

/** The frames as a tree by which each is in, each level by label. */
export function frameTree(frames: (Boxed & { label: string })[]): FrameEntry[] {
	const parent = parents(frames);
	const entries = new Map(frames.map((f): [string, FrameEntry] => [f.id, { id: f.id, label: f.label, children: [] }]));
	const top: FrameEntry[] = [];
	for (const f of frames) {
		// One in a loop of frames is shown at the top, once.
		const p = parent.get(f.id);
		const looped = !!p && ancestors(p, parent).includes(f.id);
		(p && !looped ? entries.get(p)!.children : top).push(entries.get(f.id)!);
	}
	const byLabel = (a: FrameEntry, b: FrameEntry) => a.label.localeCompare(b.label);
	for (const e of entries.values()) e.children.sort(byLabel);
	return top.sort(byLabel);
}

/** A frame round boxes, `pad` clear of them on each side. */
export function around(boxes: Rect[], pad: number): Rect {
	const x0 = Math.min(...boxes.map((b) => b.x)) - pad;
	const y0 = Math.min(...boxes.map((b) => b.y)) - pad;
	const x1 = Math.max(...boxes.map((b) => b.x + b.w)) + pad;
	const y1 = Math.max(...boxes.map((b) => b.y + b.h)) + pad;
	return { x: Math.round(x0), y: Math.round(y0), w: Math.round(x1 - x0), h: Math.round(y1 - y0) };
}

/** A canvas's frames fitted round what's in them (`fitted`), in place. Changes nothing when
    everything fits, so it can run after every change. */
export function fitFrames(canvas: { windows: Boxed[]; notes?: (Boxed & { kind?: string })[] }, pad = FRAME_PAD): void {
	const notes = canvas.notes ?? [];
	const frames = notes.filter((n) => n.kind === 'frame');
	if (!frames.length) return;
	const rects = fitted(frames, [...canvas.windows, ...notes], pad);
	for (const f of frames) {
		const r = rects.get(f.id);
		if (r) Object.assign(f, r);
	}
}

/** The room a frame leaves round what's in it. */
export const FRAME_PAD = 48;

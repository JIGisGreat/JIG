/* Multi-input sockets (docs/editors/node-editor/nodes-and-links.md#multi-input-sockets): one tall
   socket, a pill, that takes any number of links in order, each ending at its own slot. The order
   is kept on each link (`edge.data.order`) and saved as the link's `order`.

   Geometry shared by the node (drawing the pill and the drop indicator), the links (where each
   ends), the drop (where a link goes) and pick-up (which link a press takes). */

import type { GraphEdge } from './convert.svelte.ts';

let row = 0;

/** Height of one slot, in canvas pixels at zoom 1: two thirds of the node editor's row height,
    so a socket with many links stays compact. */
export function slotPx(): number {
	if (!row) {
		const rem = typeof document === 'undefined' ? 16 : parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
		row = rem; // 2/3 of --ne-row-height (1.5rem)
	}
	return row;
}

/** The links into one socket, in order: by `order`, then (for links that have none yet) as
    they were added. */
export function ordered(edges: GraphEdge[], target: string, handle: string): GraphEdge[] {
	const into = edges.filter((e) => e.target === target && e.targetHandle === handle);
	const rank = (e: GraphEdge) => (typeof e.data?.order === 'number' ? (e.data.order as number) : Infinity);
	return into
		.map((e, i) => ({ e, i }))
		.sort((a, b) => rank(a.e) - rank(b.e) || a.i - b.i)
		.map(({ e }) => e);
}

/** The links into every socket, in order, by `target|targetHandle`: one pass for what
    `ordered` does per socket. */
export function byInput(edges: GraphEdge[]): Map<string, GraphEdge[]> {
	const into = new Map<string, GraphEdge[]>();
	for (const e of edges) {
		const key = `${e.target}|${e.targetHandle}`;
		const list = into.get(key);
		if (list) list.push(e);
		else into.set(key, [e]);
	}
	const rank = (e: GraphEdge) => (typeof e.data?.order === 'number' ? (e.data.order as number) : Infinity);
	// A stable sort keeps links with no order as they were added.
	for (const list of into.values()) if (list.length > 1) list.sort((a, b) => rank(a) - rank(b));
	return into;
}

/** Every link's `order` set to its place (0, 1, …) in each multi-input socket listed. */
export function renumber(edges: GraphEdge[], sockets: Iterable<[string, string]>): GraphEdge[] {
	const place = new Map<string, number>();
	for (const [target, handle] of sockets) {
		ordered(edges, target, handle).forEach((e, k) => place.set(e.id, k));
	}
	if (!place.size) return edges;
	return edges.map((e) => (place.has(e.id) && e.data?.order !== place.get(e.id) ? { ...e, data: { ...e.data, order: place.get(e.id) } } : e));
}

/** Where dropping a link at `clientY` on a pill puts it: the gap between slots nearest the
    pointer, as in Blender. Above the pill is first, below it last; how far to the side doesn't
    matter, since the socket was already chosen (Svelte Flow's connection radius). */
export type Drop = { insert: number };

export function dropAt(rect: DOMRect, count: number, _clientX: number, clientY: number): Drop {
	if (!count) return { insert: 0 };
	const k = Math.round(((clientY - rect.top) / rect.height) * count);
	return { insert: Math.max(0, Math.min(count, k)) };
}

/** The slot a point is over, for picking a link up. */
export function slotAt(rect: DOMRect, count: number, clientY: number): number {
	if (!count) return -1;
	return Math.min(count - 1, Math.max(0, Math.floor(((clientY - rect.top) / rect.height) * count)));
}

/** The pill's element for a socket, in whichever area the pointer is over (an area can show
    the same group as another). */
export function pillElement(target: string, handle: string, clientX: number, clientY: number): HTMLElement | null {
	const all = document.querySelectorAll<HTMLElement>(
		`.svelte-flow__handle[data-nodeid="${CSS.escape(target)}"][data-handleid="${CSS.escape(handle)}"]`
	);
	let best: HTMLElement | null = null;
	let dist = Infinity;
	for (const el of all) {
		const r = el.getBoundingClientRect();
		const d = Math.hypot(clientX - (r.left + r.width / 2), clientY - Math.max(r.top, Math.min(r.bottom, clientY)));
		if (d < dist) {
			dist = d;
			best = el;
		}
	}
	return best;
}

/** Where the pointer is, for drops: Svelte Flow's connect callback doesn't say. */
export const pointer = { x: 0, y: 0 };

if (typeof window !== 'undefined') {
	window.addEventListener(
		'pointermove',
		(e) => {
			pointer.x = e.clientX;
			pointer.y = e.clientY;
		},
		{ capture: true, passive: true }
	);
}

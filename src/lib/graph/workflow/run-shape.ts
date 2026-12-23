/* What a live run sees of the document (`runKey`,
   docs/graph/execution/caching-and-live-runs.md#live-runs), and whether a drag changed it, told
   without making the document: a node moved is a new object whose data is the same, so comparing
   references finds a move costs nothing
   (docs/graph/execution/caching-and-live-runs.md#live-while-dragging). `runKey` is what's compared
   when that can't tell. */

import type { GraphEdge, GraphNode } from '../convert.svelte.ts';
import type { GroupInterface, InterfaceSocket, WorkflowDoc } from '../types.ts';

/** An interface as a run sees it: its sockets without the panels they're drawn in, which change
    no output (docs/graph/groups.md#panels). */
function runInterface({ panels: _p, ...iface }: GroupInterface): unknown {
	const sockets = (list: InterfaceSocket[]) => list.map(({ panel: _q, ...s }) => s);
	return { ...iface, inputs: sockets(iface.inputs), outputs: sockets(iface.outputs) };
}

/** The document as a live run sees it (docs/graph/execution/caching-and-live-runs.md#live-runs):
    what runs, without where nodes are or how they're drawn, so moving or folding one, or editing an
    interface's panels, doesn't run it again. */
export function runKey(doc: WorkflowDoc): string {
	const groups = Object.fromEntries(
		Object.entries(doc.groups).map(([id, g]) => [
			id,
			g.link
				? { link: g.link }
				: {
						interface: runInterface(g.interface),
						links: g.links,
						nodes: g.nodes.map(({ position: _p, parent: _f, ui, ...n }) => ({ ...n, viewer: ui.viewer, inspect: ui.inspect }))
					}
		])
	);
	return JSON.stringify({ root: doc.root, groups });
}

/** What the document is made of, by reference: the groups' JSON, the root, the groups areas are
    inside, and each live group's nodes, links and interface (as JSON). */
export interface RunShape {
	groups: unknown;
	root: string;
	paths: string;
	live: Map<string, { nodes: readonly GraphNode[]; edges: readonly GraphEdge[]; iface: string }>;
}

/** Data fields `runKey` leaves out, or reads only part of (`ui`). */
const PLACE = new Set(['ui', 'parent']);

function sameData(a: GraphNode['data'], b: GraphNode['data']): boolean {
	if (a === b) return true;
	if (a.ui?.viewer !== b.ui?.viewer || a.ui?.inspect !== b.ui?.inspect) return false;
	for (const k of Object.keys(a)) if (!PLACE.has(k) && a[k] !== b[k]) return false;
	for (const k of Object.keys(b)) if (!PLACE.has(k) && !(k in a)) return false;
	return true;
}

function sameNodes(a: readonly GraphNode[], b: readonly GraphNode[]): boolean {
	if (a === b) return true;
	if (a.length !== b.length) return false;
	for (let i = 0; i < a.length; i++) {
		const x = a[i];
		const y = b[i];
		if (x !== y && (x.id !== y.id || x.type !== y.type || !sameData(x.data, y.data))) return false;
	}
	return true;
}

function sameEdges(a: readonly GraphEdge[], b: readonly GraphEdge[]): boolean {
	if (a === b) return true;
	if (a.length !== b.length) return false;
	for (let i = 0; i < a.length; i++) {
		const x = a[i];
		const y = b[i];
		if (x !== y && (x.id !== y.id || x.source !== y.source || x.sourceHandle !== y.sourceHandle || x.target !== y.target || x.targetHandle !== y.targetHandle || x.data?.order !== y.data?.order)) return false;
	}
	return true;
}

/** Whether nothing a live run sees differs between two shapes: false when it may, so the caller
    makes the document and compares `runKey`. */
export function sameRun(a: RunShape | null, b: RunShape): boolean {
	if (!a || a.groups !== b.groups || a.root !== b.root || a.paths !== b.paths || a.live.size !== b.live.size) return false;
	for (const [id, x] of a.live) {
		const y = b.live.get(id);
		if (!y || x.iface !== y.iface || !sameNodes(x.nodes, y.nodes) || !sameEdges(x.edges, y.edges)) return false;
	}
	return true;
}

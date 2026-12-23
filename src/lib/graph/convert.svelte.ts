/* Conversion between a group definition in the workflow document
   (docs/graph/model.md#workflow-document) and the Svelte Flow nodes and edges that show it on the
   canvas. */

import type { Edge, Node } from '@xyflow/svelte';
import { inHandle, nodeDef, outHandle, socketId } from './registry.svelte.ts';
import { byInput } from './multi-input.ts';
import type { DocGroup, DocNode, GraphNodeData, GroupInterface } from './types.ts';

export type GraphNode = Node<GraphNodeData, 'jig' | 'reroute' | 'frame'>;
export type GraphEdge = Edge<Record<string, unknown>, 'socket'>;

/* The canvas is drawn at Preferences' Resolution Scale (docs/editors/preferences/interface.md),
   so a node's place and a width or height it keeps are the document's times the scale on the
   canvas, as the nodes themselves are: nodes keep their spacing at any scale, as in Blender. */

/** A width or height the document keeps, on a canvas drawn at `scale`, and back. */
export function scaledUi(ui: GraphNodeData['ui'], by: (v: number) => number): GraphNodeData['ui'] {
	if (ui.width === undefined && ui.height === undefined) return ui;
	return {
		...ui,
		...(typeof ui.width === 'number' ? { width: by(ui.width) } : {}),
		...(typeof ui.height === 'number' ? { height: by(ui.height) } : {})
	};
}

/** Back to the document's units; rounded past float noise so a round trip changes nothing. */
const unscale = (v: number, scale: number) => (scale === 1 ? v : Math.round((v / scale) * 1e6) / 1e6);

/** Size of a new, empty frame, at scale 1. */
export const FRAME_SIZE = { width: 240, height: 160 };
/** Frames sit under every node and link; nested frames over the frames they're in. */
export const FRAME_Z = -2000;

export function uid(prefix: string): string {
	return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

/** The Svelte Flow node type that draws a node: reroutes and frames have their own. */
export function flowType(type: string): GraphNode['type'] {
	const kind = nodeDef(type)?.kind;
	return kind === 'reroute' || kind === 'frame' ? kind : 'jig';
}

/** A canvas node for document node data. Frames get their saved size. */
export function canvasNode(id: string, position: { x: number; y: number }, data: GraphNodeData, scale = 1): GraphNode {
	const type = flowType(data.type);
	return {
		id,
		type,
		position,
		data,
		...(type === 'frame'
			? {
					width: data.ui.width ?? FRAME_SIZE.width * scale,
					height: data.ui.height ?? FRAME_SIZE.height * scale,
					zIndex: FRAME_Z
				}
			: {})
	};
}

export function canvasToGroup(
	name: string,
	iface: GroupInterface,
	nodes: GraphNode[],
	edges: GraphEdge[],
	scale = 1
): DocGroup {
	// Links into multi-input sockets save their place in its order (0, 1, …).
	const types = new Map(nodes.map((n) => [n.id, n.data.type]));
	const place = new Map<string, number>();
	for (const into of byInput(edges).values()) {
		const { target, targetHandle } = into[0];
		if (!targetHandle) continue;
		const sid = socketId(targetHandle);
		if (!nodeDef(types.get(target) ?? '')?.inputs.some((i) => i.id === sid && i.multi)) continue;
		into.forEach((x, k) => place.set(x.id, k));
	}
	return {
		name,
		interface: $state.snapshot(iface) as GroupInterface,
		nodes: nodes.map(
			(n): DocNode => ({
				id: n.id,
				type: n.data.type,
				position: [Math.round(n.position.x / scale), Math.round(n.position.y / scale)],
				values: n.data.values,
				properties: n.data.properties,
				ui: scale === 1 ? n.data.ui : scaledUi(n.data.ui, (v) => unscale(v, scale)),
				...(n.data.items && Object.keys(n.data.items).length ? { items: n.data.items } : {}),
				...(n.data.group ? { group: n.data.group } : {}),
				...(n.data.pair ? { pair: n.data.pair } : {}),
				...(n.data.mute ? { mute: true } : {}),
				...(n.data.parent ? { parent: n.data.parent } : {})
			})
		),
		links: edges.map((e) => ({
			id: e.id,
			from: [e.source, socketId(e.sourceHandle)],
			to: [e.target, socketId(e.targetHandle)],
			...(place.has(e.id) ? { order: place.get(e.id) } : {})
		}))
	};
}

/** Canvas data for a document node, on a canvas drawn at `scale`. */
export function nodeData(n: DocNode, scale = 1): GraphNodeData {
	const def = nodeDef(n.type);
	return {
		type: n.type,
		values: n.values ?? {},
		// Properties added to a node definition since the save get their defaults.
		properties: {
			...Object.fromEntries(def?.properties.map((p) => [p.id, p.default]) ?? []),
			...n.properties
		},
		ui: scale === 1 ? (n.ui ?? {}) : scaledUi(n.ui ?? {}, (v) => v * scale),
		...(n.items ? { items: n.items } : {}),
		...(n.group ? { group: n.group } : {}),
		...(n.pair ? { pair: n.pair } : {}),
		...(n.mute ? { mute: true } : {}),
		...(n.parent ? { parent: n.parent } : {})
	};
}

export function groupToCanvas(group: DocGroup, scale = 1): {
	nodes: GraphNode[];
	edges: GraphEdge[];
	iface: GroupInterface;
	missing: string[];
} {
	const missing = new Set<string>();
	const nodes = group.nodes.map((n): GraphNode => {
		if (!nodeDef(n.type)) missing.add(n.type);
		return canvasNode(n.id, { x: sane(n.position[0]) * scale, y: sane(n.position[1]) * scale }, nodeData(n, scale), scale);
	});
	const edges = group.links.map(
		(l): GraphEdge => ({
			id: l.id,
			type: 'socket',
			source: l.from[0],
			sourceHandle: outHandle(l.from[1]),
			target: l.to[0],
			targetHandle: inHandle(l.to[1]),
			...(l.order !== undefined ? { data: { order: l.order } } : {})
		})
	);
	return { nodes, edges, iface: onceEach(structuredClone(group.interface)), missing: [...missing] };
}

/** The interface with each socket id once, the first kept: a file written by hand or by an older
    JIG may have one twice, which the engine refuses to save now, and which draws as two rows with
    the same key. Saving writes the mended interface. */
function onceEach(iface: GroupInterface): GroupInterface {
	for (const side of ['inputs', 'outputs'] as const) {
		const seen = new Set<string>();
		iface[side] = iface[side].filter((s) => !seen.has(s.id) && !!seen.add(s.id));
	}
	return iface;
}

/** A position the canvas can show: one a hand edit made 1e300 or not a number would leave Frame
    All nowhere to frame, so it's put at the origin. */
const sane = (v: number): number => (Number.isFinite(v) && Math.abs(v) < 1e7 ? v : 0);

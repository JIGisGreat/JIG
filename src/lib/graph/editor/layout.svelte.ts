/* `GraphEditor`'s layout (../editor.svelte.ts): frames, which members keep absolute positions in
   (docs/graph/model.md#node-display), and making room as nodes are added
   (docs/editors/node-editor/editing.md#placing-nodes). */

import type { XYPosition } from '@xyflow/svelte';
import { canConvert, unusedByMenu } from '../registry.svelte.ts';
import { canvasNode, FRAME_Z, type GraphEdge, type GraphNode, uid } from '../convert.svelte.ts';
import type { ResolvedSocket } from '../types.ts';
import type { Stroke } from '#lib/app/annotate/strokes.ts';
import { EditorNodes } from './nodes.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** Space between a frame's edge and its nodes, and the height of its label strip. */
const FRAME_PAD = 16;
const FRAME_LABEL = 24;

/** A frame in `frameTree`, with the frames inside it. */
export interface FrameEntry {
	id: string;
	label: string;
	children: FrameEntry[];
}

export type Rect = { x: number; y: number; w: number; h: number };

/** The socket a moving link's stand-in comes from (`flowEdges`), which no node has. */
export const MOVING_HANDLE = 'moving';

/** Space kept between nodes pushed apart, and between a node inserted on a link and the next. */
const NODE_GAP = 24;

const changed = (a: number | undefined, b: number) => a === undefined || Math.abs(a - b) > 0.5;

/** Where nodes sit: frames, and making room for new ones. */
export class EditorLayout extends EditorNodes {
	/** The group's annotations (docs/editors/annotations.md#in-the-node-editor), in the document's
	    units: changed as any edit is, so the workflow makes the undo step, and not in a group that
	    can't be changed. */
	get annotations(): Stroke[] {
		return this.live.annotations;
	}
	set annotations(v: Stroke[]) {
		if (!this.readonly) this.live.annotations = v;
	}

	/** The group's frames as bookmarks
	    (docs/editors/node-editor/nodes-and-links.md#frames-as-bookmarks): a tree by which frame each
	    is in, each level by label. An unlabelled frame is "Frame". */
	frameTree(): FrameEntry[] {
		const frames = this.nodes.filter((n) => n.type === 'frame');
		const ids = new Set(frames.map((f) => f.id));
		const entries = new Map(frames.map((f): [string, FrameEntry] => [f.id, { id: f.id, label: f.data.ui.label || t('Frame', null, 'node'), children: [] }]));
		const top: FrameEntry[] = [];
		for (const f of frames) {
			const parent = f.data.parent && ids.has(f.data.parent) ? entries.get(f.data.parent)! : null;
			(parent ? parent.children : top).push(entries.get(f.id)!);
		}
		const byLabel = (a: FrameEntry, b: FrameEntry) => a.label.localeCompare(b.label);
		for (const e of entries.values()) e.children.sort(byLabel);
		return top.sort(byLabel);
	}

	/** The frames `id` sits in, innermost first. */
	protected ancestors(id: string): string[] {
		const out: string[] = [];
		for (let p = this.node(id)?.data.parent; p && !out.includes(p); p = this.node(p)?.data.parent) out.push(p);
		return out;
	}

	protected withParent(node: GraphNode, parent: string | undefined): GraphNode {
		const { parent: _, ...data } = node.data;
		return { ...node, data: parent ? { ...data, parent } : data };
	}

	/** Fit each frame that has nodes in it around them, inner frames first; an empty frame
	    keeps its size. Members of a frame that no longer exists are let go. Changes nothing
	    when everything already fits, so it can run after every change. */
	fitFrames(): void {
		const byId = new Map(this.nodes.map((n) => [n.id, n]));
		const updates = new Map<string, GraphNode>();
		for (const n of this.nodes) {
			if (n.data.parent && byId.get(n.data.parent)?.type !== 'frame') updates.set(n.id, this.withParent(n, undefined));
		}
		const frames = this.nodes
			.filter((n) => n.type === 'frame')
			.map((f) => ({ f, depth: this.ancestors(f.id).length }))
			.sort((a, b) => b.depth - a.depth);
		const rects = new Map<string, Rect>();
		for (const { f, depth } of frames) {
			const members = this.nodes.filter((n) => n.data.parent === f.id && !updates.has(n.id));
			let r: Rect = { x: f.position.x, y: f.position.y, w: f.width ?? 0, h: f.height ?? 0 };
			if (members.length) {
				const boxes = members.map(
					(m): Rect =>
						rects.get(m.id) ?? {
							x: m.position.x,
							y: m.position.y,
							w: m.measured?.width ?? m.width ?? 0,
							h: m.measured?.height ?? m.height ?? 0
						}
				);
				const x = Math.min(...boxes.map((b) => b.x)) - FRAME_PAD;
				const y = Math.min(...boxes.map((b) => b.y)) - FRAME_PAD - FRAME_LABEL;
				r = {
					x: Math.round(x),
					y: Math.round(y),
					w: Math.round(Math.max(...boxes.map((b) => b.x + b.w)) + FRAME_PAD - x),
					h: Math.round(Math.max(...boxes.map((b) => b.y + b.h)) + FRAME_PAD - y)
				};
			}
			rects.set(f.id, r);
			const z = FRAME_Z + depth;
			if (changed(f.position.x, r.x) || changed(f.position.y, r.y) || changed(f.width, r.w) || changed(f.height, r.h) || f.zIndex !== z || changed(f.data.ui.width, r.w) || changed(f.data.ui.height, r.h)) {
				updates.set(f.id, {
					...f,
					position: { x: r.x, y: r.y },
					width: r.w,
					height: r.h,
					zIndex: z,
					data: { ...f.data, ui: { ...f.data.ui, width: r.w, height: r.h } }
				});
			}
		}
		if (updates.size) this.nodes = this.nodes.map((n) => updates.get(n.id) ?? n);
	}

	/** Where the members of dragged frames started, while a drag is under way. */
	private frameDrag: { frame: string; from: XYPosition; members: Map<string, XYPosition> } | null = null;

	/** The nodes a drag is moving, frames' members too, while it's under way: their links are
	    drawn by `MovingLinks.svelte` rather than Svelte Flow, which would make each of them again,
	    and set some 30 values on it, at every step of the move (H188). */
	moving = $state.raw<ReadonlySet<string> | null>(null);

	/** Whether a link is one of a moving node's. */
	movesWith(e: GraphEdge, moving = this.moving): boolean {
		return !!moving && (moving.has(e.source) || moving.has(e.target));
	}

	/** Each moving link as Svelte Flow is given it, and back. */
	#standIns = new WeakMap<GraphEdge, GraphEdge>();
	#originals = new WeakMap<GraphEdge, GraphEdge>();
	/** A moving link as Svelte Flow is given it: from a socket that isn't there, so it draws
	    nothing, but still has Svelte Flow draw its nodes while it's in view, as the link would,
	    and they aren't drawn again when the move ends. The same object each time it's asked. */
	private standIn(e: GraphEdge): GraphEdge {
		let s = this.#standIns.get(e);
		if (!s) {
			s = { ...e, sourceHandle: MOVING_HANDLE };
			this.#standIns.set(e, s);
			this.#originals.set(s, e);
		}
		return s;
	}

	#flowEdges = $derived(this.moving ? this.edges.map((e) => (this.movesWith(e) ? this.standIn(e) : e)) : this.edges);
	/** The links Svelte Flow draws: all but a move's, which are stand-ins. What it gives back (a
	    link selected, deleted or made) has the moving links themselves again. */
	get flowEdges(): GraphEdge[] {
		return this.#flowEdges;
	}
	set flowEdges(v: GraphEdge[]) {
		let byId: Map<string, GraphEdge> | null = null;
		const original = (e: GraphEdge): GraphEdge => {
			const o = this.#originals.get(e);
			if (o) return o;
			byId ??= new Map(this.edges.map((x) => [x.id, x]));
			return { ...e, sourceHandle: byId.get(e.id)?.sourceHandle ?? null };
		};
		const out = v.map((e) => (e.sourceHandle === MOVING_HANDLE ? original(e) : e));
		if (out.length !== this.edges.length || out.some((e, i) => e !== this.edges[i])) this.edges = out;
	}

	/** The nodes as Svelte Flow is given them. What it writes back during a drag has `dragging`
	    taken off: it draws a dragged node even out of view, before the others in view, so as a
	    drag began and ended the out-of-view nodes a link keeps drawn changed places in its list
	    and were moved in the page, every element in them styled again (29,000 for 1,000 nodes).
	    G never set it; a drag is known by its handlers (`dragStart`, `dragStop`). */
	get flowNodes(): GraphNode[] {
		return this.nodes;
	}
	set flowNodes(v: GraphNode[]) {
		this.nodes = v.some((n) => n.dragging) ? v.map((n) => (n.dragging ? { ...n, dragging: false } : n)) : v;
	}

	/** A drag started: dragging a frame moves everything in it. Nothing dragged (G put back),
	    nothing moves. */
	dragStart(dragged: GraphNode[]): void {
		this.frameDrag = null;
		const ids = new Set(dragged.map((n) => n.id));
		this.moving = ids.size ? ids : null;
		const frame = dragged.find((n) => n.type === 'frame');
		if (!frame) return;
		const frames = new Set(dragged.filter((n) => n.type === 'frame').map((n) => n.id));
		const members = new Map<string, XYPosition>();
		for (const n of this.nodes) {
			// Selected nodes are dragged by Svelte Flow already.
			if (!ids.has(n.id) && this.ancestors(n.id).some((a) => frames.has(a))) members.set(n.id, { ...n.position });
		}
		this.frameDrag = { frame: frame.id, from: { ...frame.position }, members };
		if (members.size) this.moving = new Set([...ids, ...members.keys()]);
	}

	drag(dragged: GraphNode[]): void {
		const fd = this.frameDrag;
		const frame = fd && dragged.find((n) => n.id === fd.frame);
		if (!fd || !frame || !fd.members.size) return;
		const dx = frame.position.x - fd.from.x;
		const dy = frame.position.y - fd.from.y;
		this.nodes = this.nodes.map((n) => {
			const from = fd.members.get(n.id);
			return from ? { ...n, position: { x: from.x + dx, y: from.y + dy } } : n;
		});
	}

	/** A drag ended. As in Blender, a node dropped inside a frame joins it (the innermost
	    one, if frames are nested). */
	dragStop(dragged: GraphNode[]): void {
		this.frameDrag = null;
		this.moving = null;
		const ids = new Set(dragged.map((n) => n.id));
		const frames = this.nodes.filter((f) => f.type === 'frame' && !ids.has(f.id));
		const joins = new Map<string, string>();
		for (const d of dragged) {
			const n = this.node(d.id);
			if (!n || n.type === 'frame' || (n.data.parent && ids.has(n.data.parent))) continue;
			const cx = n.position.x + (n.measured?.width ?? 0) / 2;
			const cy = n.position.y + (n.measured?.height ?? 0) / 2;
			const target = frames
				.filter((f) => cx >= f.position.x && cx <= f.position.x + (f.width ?? 0) && cy >= f.position.y && cy <= f.position.y + (f.height ?? 0))
				.sort((a, b) => this.ancestors(b.id).length - this.ancestors(a.id).length)[0];
			// Only into a frame inside the one it's in: with frames fitting their nodes, a node
			// never leaves its own frame by being dragged (Alt+P takes it out).
			if (target && target.id !== n.data.parent && (!n.data.parent || this.ancestors(target.id).includes(n.data.parent))) {
				joins.set(n.id, target.id);
			}
		}
		if (joins.size) this.nodes = this.nodes.map((n) => (joins.has(n.id) ? this.withParent(n, joins.get(n.id)) : n));
	}

	/** Blender's Ctrl+J: put the selected nodes in a new frame. */
	joinInFrame(): void {
		const type = this.findKind('frame');
		const selected = this.nodes.filter((n) => n.selected);
		if (!type || !selected.length) return;
		const ids = new Set(selected.map((n) => n.id));
		const top = selected.filter((n) => !n.data.parent || !ids.has(n.data.parent));
		const parents = new Set(top.map((n) => n.data.parent));
		const parent = parents.size === 1 ? [...parents][0] : undefined;
		const frame = canvasNode(
			uid('n'),
			{ x: Math.min(...top.map((n) => n.position.x)), y: Math.min(...top.map((n) => n.position.y)) },
			{ type, values: {}, properties: {}, ui: {}, ...(parent ? { parent } : {}) }
		);
		const members = new Set(top.map((n) => n.id));
		this.nodes = [frame, ...this.nodes.map((n) => (members.has(n.id) ? this.withParent(n, frame.id) : n))];
	}

	/** Blender's Alt+P: take the selected nodes out of their frames. */
	removeFromFrames(): void {
		const selected = new Set(this.nodes.filter((n) => n.selected).map((n) => n.id));
		this.nodes = this.nodes.map((n) =>
			selected.has(n.id) && n.data.parent && !selected.has(n.data.parent) ? this.withParent(n, undefined) : n
		);
	}

	/** A new node between two others joins their frame if they share one. */
	protected sharedParent(a: string, b: string): { parent?: string } {
		const pa = this.node(a)?.data.parent;
		return pa && pa === this.node(b)?.data.parent ? { parent: pa } : {};
	}

	// ── Making room (docs/editors/node-editor/editing.md#placing-nodes) ────────────────────

	/** A link a node dropped on it would be inserted into, as in Blender: the node has no links
	    and has an input that takes what the link carries (one its menus' values use) and an output
	    its target takes. */
	insertSockets(nodeId: string, edgeId: string): { input: ResolvedSocket; output: ResolvedSocket } | null {
		const node = this.node(nodeId);
		const e = this.edges.find((x) => x.id === edgeId);
		if (!node || !e || this.readonly || e.source === nodeId || e.target === nodeId) return null;
		if (node.type === 'frame' || this.edges.some((x) => x.source === nodeId || x.target === nodeId)) return null;
		const from = this.socket(e.source, e.sourceHandle);
		const to = this.socket(e.target, e.targetHandle);
		if (!from || !to) return null;
		const { inputs, outputs } = this.sockets(nodeId);
		const best = <T extends ResolvedSocket>(list: T[], ok: (s: T) => [boolean, boolean]) =>
			list.find((s) => !s.virtual && ok(s)[0]) ?? list.find((s) => !s.virtual && ok(s)[1]);
		const used = inputs.filter((s) => !unusedByMenu(node.data, s, inputs, () => false));
		const input = best(used, (s) => [s.type.id === from.type.id, canConvert(from.type.id, s.type.id)]);
		const reroute = this.node(e.target)?.type === 'reroute';
		const output = best(outputs, (s) => [s.type.id === to.type.id, reroute || canConvert(s.type.id, to.type.id)]);
		return input && output ? { input, output } : null;
	}

	/** Put a node on a link: the link's source into the node, the node into the link's target.
	    Nodes downstream that are in the way move right, as Blender's auto-offset does. */
	insertOnLink(nodeId: string, edgeId: string): boolean {
		const sockets = this.insertSockets(nodeId, edgeId);
		const e = this.edges.find((x) => x.id === edgeId);
		if (!sockets || !e) return false;
		this.edges = [
			...this.edges.filter((x) => x.id !== edgeId),
			{ id: uid('l'), type: 'socket', source: e.source, sourceHandle: e.sourceHandle, target: nodeId, targetHandle: sockets.input.handle },
			{ ...e, id: uid('l'), source: nodeId, sourceHandle: sockets.output.handle, selected: false }
		];
		const node = this.node(nodeId);
		const target = this.node(e.target);
		if (!node || !target) return true;
		const right = node.position.x + (node.measured?.width ?? 0) + NODE_GAP;
		const shift = right - target.position.x;
		if (shift <= 0) return true;
		// The target and everything downstream of it, by a walk with a stack.
		const moved = new Set<string>();
		const stack = [target.id];
		while (stack.length) {
			const id = stack.pop()!;
			if (moved.has(id) || id === nodeId) continue;
			moved.add(id);
			for (const x of this.edges) if (x.source === id) stack.push(x.target);
		}
		this.nodes = this.nodes.map((n) => (moved.has(n.id) && n.type !== 'frame' ? { ...n, position: { x: n.position.x + shift, y: n.position.y } } : n));
		return true;
	}

	/** Nodes that `ids` were dropped on, or added on top of, move out of the way (each the
	    shortest way out), and push the nodes they then land on in turn. Frames and reroutes
	    stay put. */
	pushApart(ids: Iterable<string>): void {
		const moved = new Set(ids);
		const boxes = new Map<string, Rect>();
		for (const n of this.nodes) {
			if (n.type === 'frame' || n.type === 'reroute' || !n.measured?.width) continue;
			boxes.set(n.id, { x: n.position.x, y: n.position.y, w: n.measured.width, h: n.measured.height ?? 0 });
		}
		const overlap = (a: Rect, b: Rect) =>
			a.x < b.x + b.w + NODE_GAP && b.x < a.x + a.w + NODE_GAP && a.y < b.y + b.h + NODE_GAP && b.y < a.y + a.h + NODE_GAP;
		const queue = [...moved].filter((id) => boxes.has(id));
		const pushed = new Set<string>();
		for (let steps = 0; queue.length && steps < 500; steps++) {
			const a = boxes.get(queue.shift()!)!;
			for (const [id, b] of boxes) {
				if (moved.has(id) || b === a || !overlap(a, b)) continue;
				const ways = [
					{ x: a.x + a.w + NODE_GAP - b.x, y: 0 },
					{ x: a.x - NODE_GAP - (b.x + b.w), y: 0 },
					{ x: 0, y: a.y + a.h + NODE_GAP - b.y },
					{ x: 0, y: a.y - NODE_GAP - (b.y + b.h) }
				];
				const way = ways.reduce((m, w) => (Math.abs(w.x) + Math.abs(w.y) < Math.abs(m.x) + Math.abs(m.y) ? w : m));
				b.x += way.x;
				b.y += way.y;
				pushed.add(id);
				queue.push(id);
			}
		}
		if (!pushed.size) return;
		this.nodes = this.nodes.map((n) => {
			const b = pushed.has(n.id) ? boxes.get(n.id) : undefined;
			return b ? { ...n, position: { x: b.x, y: b.y } } : n;
		});
	}
}

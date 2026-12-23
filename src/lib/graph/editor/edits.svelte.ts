/* `GraphEditor`'s edits of several nodes (../editor.svelte.ts,
   docs/editors/node-editor/editing.md#editing): reroutes, the viewer, copy and paste, delete with
   reconnect, and swap. */

import { tick } from 'svelte';
import type { XYPosition } from '@xyflow/svelte';
import {
	canConvert,
	inHandle,
	internalLinks,
	nodeDef,
	outHandle,
	registry,
	resolveSockets,
	socketId
} from '../registry.svelte.ts';
import { canvasNode, type GraphEdge, type GraphNode, uid } from '../convert.svelte.ts';
import type { DocGroup, GraphNodeData, NodeKind, ResolvedSocket } from '../types.ts';
import { EditorLayout } from './layout.svelte.ts';

/** Size of a reroute's dot. */
export const REROUTE_SIZE = 12;

/** Copied nodes (Ctrl+C), shared by every area and workflow: the nodes, the links between them,
    and the group definitions their instances use, for pasting into another workflow. */
interface Clip {
	nodes: GraphNode[];
	edges: GraphEdge[];
	groups: Record<string, DocGroup>;
}

let clipboard: Clip | null = null;

/** A plain copy of state (proxies included), typed as what went in. */
const copy = <T>(value: T): T => $state.snapshot(value as unknown) as T;

/** Kinds a node's type can be swapped between (Blender's Swap). */
const SWAPPABLE = new Set<NodeKind>(['node', 'group', 'preview']);

/** Edits of several nodes at once, as Blender's Edit menu has them. */
export class EditorEdits extends EditorLayout {
	// ── Reroutes and the viewer ──────────────────────────────────────────────

	/** Blender's Shift+right-drag across links: a reroute on each link, at the points given
	    (flow coordinates). */
	addReroutes(cuts: { edge: string; at: XYPosition }[]): void {
		const type = this.findKind('reroute');
		const def = type && nodeDef(type);
		if (!def || !cuts.length) return;
		const input = inHandle(def.inputs[0].id);
		const output = outHandle(def.outputs[0].id);
		const added: GraphNode[] = [];
		const links: GraphEdge[] = [];
		const cut = new Set<string>();
		for (const { edge: id, at } of cuts) {
			const e = this.edges.find((e) => e.id === id);
			if (!e || cut.has(id)) continue;
			cut.add(id);
			const r = canvasNode(
				uid('n'),
				{ x: at.x - REROUTE_SIZE / 2, y: at.y - REROUTE_SIZE / 2 },
				{ type: type!, values: {}, properties: {}, ui: {}, ...(this.sharedParent(e.source, e.target)) }
			);
			added.push(r);
			links.push(
				{ id: uid('l'), type: 'socket', source: e.source, sourceHandle: e.sourceHandle, target: r.id, targetHandle: input },
				{ id: uid('l'), type: 'socket', source: r.id, sourceHandle: output, target: e.target, targetHandle: e.targetHandle }
			);
		}
		this.nodes = [...this.nodes, ...added];
		// The reroutes' handles exist once they're drawn and measured, so link a frame later.
		this.edges = this.edges.filter((e) => !cut.has(e.id));
		tick().then(() => requestAnimationFrame(() => (this.edges = [...this.edges, ...links])));
	}

	/** Blender's Ctrl+Shift+click: link the node's output to the group's viewer, a Preview
	    node added the first time. Clicking the same node again moves to its next output.
	    Resolves to the viewer's id once the link is in place, or null if the node has no
	    outputs to view. */
	async view(nodeId: string): Promise<string | null> {
		const node = this.node(nodeId);
		const kind = node && this.kindOf(node);
		const previewType = registry.nodes.find((d) => d.kind === 'preview');
		const outputs = this.sockets(nodeId).outputs.filter((s) => !s.virtual);
		if (!node || !previewType || kind === 'preview' || kind === 'frame' || !outputs.length) return null;

		let viewer = this.nodes.find((n) => n.data.ui.viewer && this.kindOf(n) === 'preview');
		const current = viewer && this.edges.find((e) => e.target === viewer!.id);
		const at = current?.source === nodeId ? outputs.findIndex((s) => s.handle === current.sourceHandle) : -1;
		const output = outputs[(at + 1) % outputs.length];
		if (!viewer) {
			// To the right of the node, moved down past any node already there.
			const size = { w: 180, h: 80 };
			const at = { x: node.position.x + (node.measured?.width ?? 180) + 60, y: node.position.y };
			const overlaps = () =>
				this.nodes.some(
					(n) =>
						n.type !== 'frame' &&
						at.x < n.position.x + (n.measured?.width ?? 0) &&
						at.x + size.w > n.position.x &&
						at.y < n.position.y + (n.measured?.height ?? 0) &&
						at.y + size.h > n.position.y
				);
			for (let i = 0; i < 50 && overlaps(); i++) at.y += 40;
			viewer = canvasNode(
				uid('n'),
				at,
				{ type: previewType.id, values: {}, properties: {}, ui: { viewer: true }, ...(node.data.parent ? { parent: node.data.parent } : {}) }
			);
			this.nodes = [...this.nodes, viewer];
			await tick();
			await new Promise(requestAnimationFrame);
		}
		const target = viewer.id;
		this.edges = [
			...this.edges.filter((e) => e.target !== target),
			{ id: uid('l'), type: 'socket', source: nodeId, sourceHandle: output.handle, target, targetHandle: inHandle(previewType.inputs[0].id) }
		];
		return target;
	}

	/** What a live run from this area runs (docs/graph/execution/caching-and-live-runs.md#live-runs):
	    this group's Viewer while something's linked to it, by engine path, else the Group Output
	    (undefined). */
	liveTarget(): string | undefined {
		const viewer = this.nodes.find((n) => n.data.ui.viewer && this.kindOf(n) === 'preview');
		const input = registry.nodes.find((d) => d.kind === 'preview')?.inputs[0];
		return viewer && input && this.linksInto(viewer.id, inHandle(input.id)).length ? this.prefix + viewer.id : undefined;
	}

	// ── Copy, paste, duplicate (docs/editors/node-editor/editing.md#editing) ─────────────

	/** The selected nodes (a selected frame brings what's in it, and either node of a zone the
	    other), the links between them, and the group definitions their instances use, at any
	    depth. */
	private collect(): Clip | null {
		const picked = new Set(this.nodes.filter((n) => n.selected).map((n) => n.id));
		if (!picked.size) return null;
		for (const n of this.nodes) if (this.ancestors(n.id).some((a) => picked.has(a))) picked.add(n.id);
		const ids = this.withPairs(picked);
		const nodes = copy(this.nodes.filter((n) => ids.has(n.id)));
		const edges = copy(this.edges.filter((e) => ids.has(e.source) && ids.has(e.target)));
		const all = this.allGroups();
		const groups: Record<string, DocGroup> = {};
		const stack = nodes.map((n) => n.data.group).filter((g): g is string => !!g);
		while (stack.length) {
			const gid = stack.pop()!;
			if (groups[gid] || !all[gid]) continue;
			groups[gid] = copy(all[gid]);
			for (const n of all[gid].nodes) if (n.group) stack.push(n.group);
		}
		return { nodes, edges, groups };
	}

	/** Blender's Ctrl+C. Returns how many nodes were copied. */
	copySelected(): number {
		const clip = this.collect();
		if (clip) clipboard = clip;
		return clip?.nodes.length ?? 0;
	}

	get canPaste(): boolean {
		return !!clipboard && !this.readonly;
	}

	/** Blender's Ctrl+V: the copied nodes, centred on `at` (flow coordinates), or beside where
	    they were. Pasted nodes are selected. */
	paste(at?: XYPosition): GraphNode[] {
		return clipboard ? this.place(clipboard, at) : [];
	}

	/** Blender's Shift+D: copies of the selected nodes where they are, selected, for the canvas
	    to grab. The clipboard isn't touched. */
	duplicateSelected(): GraphNode[] {
		const clip = this.collect();
		return clip ? this.place(clip, undefined, { x: 0, y: 0 }) : [];
	}

	private place(clip: Clip, at?: XYPosition, offset: XYPosition = { x: 40, y: 40 }): GraphNode[] {
		if (this.readonly || !clip.nodes.length) return [];
		// Definitions this workflow doesn't have yet come with them.
		const missing = Object.entries(clip.groups).filter(([id]) => !this.groups[id]);
		if (missing.length) this.groups = { ...this.groups, ...copy(Object.fromEntries(missing)) };
		const outputs = new Set(this.nodes.filter((n) => this.kindOf(n) === 'group_output').map((n) => n.data.type));
		const ids = new Map<string, string>();
		for (const n of clip.nodes) {
			const kind = nodeDef(n.data.type)?.kind;
			if (kind === 'group_output' && outputs.has(n.data.type)) continue;
			const g = n.data.group;
			if (kind === 'group' && g && (g === this.groupId || this.contains(g, this.groupId) || this.linksSelf(g))) continue;
			ids.set(n.id, uid('n'));
		}
		if (!ids.size) return [];
		const kept = clip.nodes.filter((n) => ids.has(n.id));
		// The middle of what was copied, as it was last measured.
		const x0 = Math.min(...kept.map((n) => n.position.x));
		const y0 = Math.min(...kept.map((n) => n.position.y));
		const x1 = Math.max(...kept.map((n) => n.position.x + (n.measured?.width ?? 0)));
		const y1 = Math.max(...kept.map((n) => n.position.y + (n.measured?.height ?? 0)));
		const dx = at ? at.x - (x0 + x1) / 2 : offset.x;
		const dy = at ? at.y - (y0 + y1) / 2 : offset.y;
		const added = kept.map((n) => {
			const { parent, pair, ...data } = copy(n.data);
			const p = parent && ids.get(parent);
			// A zone Input pairs with the copy of its Output.
			const paired = pair && ids.get(pair);
			return {
				...canvasNode(ids.get(n.id)!, { x: n.position.x + dx, y: n.position.y + dy }, { ...data, ...(p ? { parent: p } : {}), ...(paired ? { pair: paired } : {}) }),
				selected: true
			};
		});
		const links: GraphEdge[] = clip.edges
			.filter((e) => ids.has(e.source) && ids.has(e.target))
			.map((e) => ({ ...e, id: uid('l'), source: ids.get(e.source)!, target: ids.get(e.target)!, selected: false }));
		this.nodes = [...this.nodes.map((n) => (n.selected ? { ...n, selected: false } : n)), ...added];
		this.edges = this.edges.map((e) => (e.selected ? { ...e, selected: false } : e));
		// Handles exist once the new nodes are drawn and measured: link them a frame later.
		tick().then(() =>
			requestAnimationFrame(() => {
				this.edges = [...this.edges, ...links];
				this.dropInvalidEdges();
			})
		);
		return added;
	}

	/** What deleting `nodes` and `edges` takes (Svelte Flow's `onbeforedelete`): either node of
	    a zone takes the other, and the other's links
	    (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor). */
	deleting(nodes: GraphNode[], edges: GraphEdge[]): { nodes: GraphNode[]; edges: GraphEdge[] } | true {
		const ids = this.withPairs(nodes.map((n) => n.id));
		if (ids.size === nodes.length) return true;
		const taken = new Set(edges.map((e) => e.id));
		return {
			nodes: this.nodes.filter((n) => ids.has(n.id)),
			edges: [...edges, ...this.edges.filter((e) => !taken.has(e.id) && (ids.has(e.source) || ids.has(e.target)))]
		};
	}

	// ── Delete with reconnect, swap (docs/editors/node-editor/editing.md#editing) ──────────

	/** Blender's Ctrl+X: delete the selected nodes, linking what fed each one to what it fed,
	    through the inputs a muted node would pass on (`internalLinks`). */
	dissolveSelected(): void {
		if (this.readonly) return;
		const doomed = [...this.withPairs(this.nodes.filter((n) => n.selected).map((n) => n.id))];
		if (!doomed.length) return;
		let edges = this.edges;
		for (const id of doomed) {
			const node = this.node(id);
			if (!node) continue;
			const linked = (h: string) => edges.some((e) => (e.source === id && e.sourceHandle === h) || (e.target === id && e.targetHandle === h));
			const { inputs, outputs } = this.sockets(id);
			const pairs = node.type === 'frame' ? [] : internalLinks(inputs, outputs, linked);
			const added: GraphEdge[] = [];
			for (const [inp, out] of pairs) {
				const from = edges.find((e) => e.target === id && e.targetHandle === inp.handle);
				if (!from) continue;
				const type = this.socket(from.source, from.sourceHandle)?.type.id;
				for (const to of edges.filter((e) => e.source === id && e.sourceHandle === out.handle)) {
					const dest = this.socket(to.target, to.targetHandle);
					const reroute = this.node(to.target)?.type === 'reroute';
					if (!type || !dest || dest.virtual || (!reroute && !canConvert(type, dest.type.id))) continue;
					added.push({ ...to, id: uid('l'), source: from.source, sourceHandle: from.sourceHandle, selected: false });
				}
			}
			edges = [...edges.filter((e) => e.source !== id && e.target !== id), ...added];
		}
		const gone = new Set(doomed);
		this.nodes = this.nodes.filter((n) => !gone.has(n.id));
		this.edges = edges;
		tick().then(() => this.dropInvalidEdges());
	}

	/** Types a node can be swapped to: what the Add menu offers, without layout nodes, Group Input
	    and Output. Ids as in the Add menu (`group:<id>` for a group). */
	canSwap(node: GraphNode): boolean {
		const kind = this.kindOf(node);
		return !this.readonly && !!kind && SWAPPABLE.has(kind);
	}

	/** Blender's Swap: change a node's type in place, keeping its position, label, colour, the
	    values and links of sockets the new type has too (by id, then name, then type), and
	    dropping the rest. `to` is a node type id or `group:<definition id>`. */
	swapType(id: string, to: string): void {
		const node = this.node(id);
		if (!node || !this.canSwap(node)) return;
		const group = to.startsWith('group:') ? to.slice('group:'.length) : undefined;
		const type = group ? this.findKind('group') : to;
		const def = type && nodeDef(type);
		if (!def || !SWAPPABLE.has(def.kind)) return;
		if (group && !this.insertableGroups().some((g) => g.id === group)) return;
		const old = this.sockets(id);
		const keepProps = Object.fromEntries(
			def.properties.map((p) => {
				const v = node.data.properties[p.id];
				return [p.id, v !== undefined && p.options.some((o) => o.value === v) ? v : p.default];
			})
		);
		const { group: _g, items: _i, ...rest } = node.data;
		const data: GraphNodeData = {
			...rest,
			type: def.id,
			properties: keepProps,
			values: {},
			...(group ? { group } : {}),
			...(node.data.type === def.id && node.data.items ? { items: node.data.items } : this.startingItems(def, keepProps))
		};
		const fresh = resolveSockets(data, this.iface, this.groupIface, this.widgetHints);
		// Each old socket's match on the new type: same id, else same name, else the first
		// unclaimed socket of the same type.
		const match = (from: ResolvedSocket[], into: ResolvedSocket[]) => {
			const map = new Map<string, ResolvedSocket>();
			const taken = new Set<string>();
			const real = into.filter((s) => !s.virtual);
			for (const pass of [(a: ResolvedSocket, b: ResolvedSocket) => a.id === b.id, (a: ResolvedSocket, b: ResolvedSocket) => a.name === b.name, (a: ResolvedSocket, b: ResolvedSocket) => a.type.id === b.type.id]) {
				for (const s of from) {
					if (s.virtual || map.has(s.handle)) continue;
					const hit = real.find((n) => !taken.has(n.handle) && pass(s, n));
					if (hit) {
						map.set(s.handle, hit);
						taken.add(hit.handle);
					}
				}
			}
			return map;
		};
		const ins = match(old.inputs, fresh.inputs);
		const outs = match(old.outputs, fresh.outputs);
		for (const [h, n] of ins) {
			const value = node.data.values[socketId(h)];
			if (value !== undefined && n.type.id === old.inputs.find((s) => s.handle === h)?.type.id) data.values[n.id] = value;
		}
		const edges: GraphEdge[] = [];
		const filled = new Set<string>();
		for (const e of this.edges) {
			if (e.target === id) {
				const n = e.targetHandle && ins.get(e.targetHandle);
				if (!n || (!n.input?.multi && filled.has(n.handle))) continue;
				filled.add(n.handle);
				edges.push({ ...e, targetHandle: n.handle });
			} else if (e.source === id) {
				const n = e.sourceHandle && outs.get(e.sourceHandle);
				if (n) edges.push({ ...e, sourceHandle: n.handle });
			} else edges.push(e);
		}
		this.nodes = this.nodes.map((n) => (n.id === id ? { ...canvasNode(id, n.position, data), selected: n.selected } : n));
		this.edges = edges;
		if (node.data.type !== def.id) this.followDefaults(id, def);
		tick().then(() => this.dropInvalidEdges(id));
	}
}

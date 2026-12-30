/* A group definition being edited (../editor.svelte.ts): its nodes, links and interface as Svelte
   Flow draws them, and what's looked up in them. */

import { SvelteMap } from 'svelte/reactivity';
import { internalLinkPriority, nodeDef } from '../registry.svelte.ts';
import type { Stroke } from '#lib/app/annotate/strokes.ts';
import type { GraphEdge, GraphNode } from '../convert.svelte.ts';
import { byInput } from '../multi-input.ts';
import type { GraphNodeData, GroupInterface } from '../types.ts';
import { zoneKey, zoneNodes, zonesOf } from '../zones.ts';
import { fieldKey, fieldNodes, fieldsOf } from '../fields.ts';

/** A group definition being edited: on one or more canvases. */
export class LiveGroup {
	#nodes = $state.raw<GraphNode[]>([]);
	get nodes(): GraphNode[] {
		return this.#nodes;
	}
	set nodes(v: GraphNode[]) {
		this.#nodes = v;
		this.syncData(v);
		const key = zoneKey(v, nodeDef);
		if (key !== this.zoneKey) this.zoneKey = key;
		const fields = fieldKey(v, nodeDef);
		if (fields !== this.fieldKey) this.fieldKey = fields;
	}
	/** Each node's data by id, a signal each: what reads a node's data through this runs again
	    only when that node's data changes, not whenever any node moves or is measured, which
	    replace the list (QA-154). */
	readonly data = new SvelteMap<string, GraphNodeData>();
	/** The same, to compare against without reading the signals. */
	#dataSet = new Map<string, GraphNodeData>();
	private syncData(v: GraphNode[]): void {
		for (const n of v) {
			if (this.#dataSet.get(n.id) === n.data) continue;
			this.#dataSet.set(n.id, n.data);
			this.data.set(n.id, n.data);
		}
		if (this.#dataSet.size <= v.length) return;
		const ids = new Set(v.map((n) => n.id));
		for (const id of [...this.#dataSet.keys()]) {
			if (ids.has(id)) continue;
			this.#dataSet.delete(id);
			this.data.delete(id);
		}
	}
	edges = $state.raw<GraphEdge[]>([]);
	/** The nodes by id. */
	byId = $derived(new Map(this.nodes.map((n) => [n.id, n])));
	/** The links into each socket, in order, by `node|handle`. */
	into = $derived(byInput(this.edges));
	/** The root graph is a group too (docs/PHILOSOPHY.md#graph-principles). */
	iface = $state<GroupInterface>({ inputs: [], outputs: [] });
	/** Its annotations, in the document's units, not the canvas's (docs/editors/annotations.md). */
	annotations = $state.raw<Stroke[]>([]);
	/** The nodes whose kinds decide what's in each zone, a line each, set with the nodes: state
	    that changes only when they do, so moving and measuring nodes, which replace the list,
	    don't have every link look at the zones again. */
	private zoneKey = $state('');
	/** Which zone each node is in, from the links
	 * (docs/graph/zones/how-zones-run.md#whats-in-a-zone). */
	zones = $derived(zonesOf(zoneNodes(this.zoneKey, nodeDef), this.edges));
	/** The nodes that take or give a field, a line each, as `zoneKey`. */
	private fieldKey = $state('');
	/** Which sockets carry a field, from the links (docs/graph/fields.md#where-a-field-goes). */
	fields = $derived(fieldsOf(fieldNodes(this.fieldKey, nodeDef), this.edges, internalLinkPriority));
}

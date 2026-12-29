/* The base of `GraphEditor` (../editor.svelte.ts): an area's path into a workflow's groups, what's
   on its canvas, and the lookups every edit uses. */

import type { GraphDoc } from '../editor.svelte.ts';
import { type CacheMode, report } from '#lib/app/engine.svelte.ts';
import { canConvert, fixedSockets, internalLinkPriority, nodeDef, registry, resolveSockets, socketType } from '../registry.svelte.ts';
import type { Stroke } from '#lib/app/annotate/strokes.ts';
import { canvasToGroup, type GraphEdge, type GraphNode } from '../convert.svelte.ts';
import { byInput } from '../multi-input.ts';
import type {
	DocGroup,
	GraphNodeData,
	GroupInterface,
	NodeDescriptor,
	NodeKind,
	ResolvedSocket,
	WidgetHints
} from '../types.ts';
import { widgetHints } from './hints.ts';
import { zoneKey, zoneNodes, zonesOf, type Zones } from '../zones.ts';
import { fieldKey, fieldNodes, fieldsOf, type Fields } from '../fields.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';

export type Side = 'inputs' | 'outputs';

/** Link keys name a group of another saved workflow: `lib:<workflow>:<group>`
    (docs/graph/groups.md#linked-workflows). */
export const LINK_PREFIX = 'lib:';
/** A prompt asset is linked like a group, under its own key (docs/ai/prompts.md). */
export const PROMPT_PREFIX = 'prompt:';

/** Links into an asset library are `lib@<library>:…` and `prompt@<library>:…` (docs/library/assets.md#asset-libraries). */
export const isLinkKey = (id: string | null | undefined): boolean => !!id && /^(lib:|prompt:|lib@|prompt@)/.test(id);

/** One level of the breadcrumb: a group, and the instance node it was entered through. */
export interface PathEntry {
	group: string;
	instance: string | null;
}

export function without<T>(record: Record<string, T>, key: string): Record<string, T> {
	const rest = { ...record };
	delete rest[key];
	return rest;
}

/** A group definition being edited: on one or more canvases. */
export class LiveGroup {
	#nodes = $state.raw<GraphNode[]>([]);
	get nodes(): GraphNode[] {
		return this.#nodes;
	}
	set nodes(v: GraphNode[]) {
		this.#nodes = v;
		const key = zoneKey(v, nodeDef);
		if (key !== this.zoneKey) this.zoneKey = key;
		const fields = fieldKey(v, nodeDef);
		if (fields !== this.fieldKey) this.fieldKey = fields;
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

const EMPTY = new LiveGroup();

/** One area's view of a workflow's graph: its path into nested groups, the live group at the end
    of it, and what's looked up there. The layers above add the edits (`../editor.svelte.ts`). */
export class EditorView {
	doc: GraphDoc;
	/** From the root to the group on this canvas. */
	path = $state.raw<PathEntry[]>([]);
	/** The node whose label is being edited in its header (F2), if any. */
	renaming = $state<string | null>(null);
	/** The link a node being dragged would be inserted into if dropped now, if any. */
	insertTarget = $state<string | null>(null);
	/** The area reuses cached results when it runs (its View › Cache setting, kept in the
	    area's state; docs/graph/execution/caching-and-live-runs.md#caching). Set by the area. */
	reuseResults: () => boolean = () => true;
	/** Open the area's sidebar on the Workflow tab, where the workflow's parameters are set. */
	showParameters: () => void = () => {};
	/** How many runs Run queues (the area's count by Run, docs/graph/execution/run-queue.md).
	    Set by the area. */
	runCount: () => number = () => 1;

	/** Svelte Flow's refresh of nodes' handle positions on this area's canvas, given by
	    `HandleRefresh.svelte` while it's shown. */
	updateInternals: ((ids: string[]) => void) | null = null;
	private refreshing = new Set<string>();

	/** Have Svelte Flow measure a node's handles again (its sockets changed), together with
	    every other node asked for in the same moment: each refresh is a pass over every node,
	    and hiding unused sockets on 500 nodes asks for 500. */
	refreshHandles(id: string): void {
		if (!this.refreshing.size)
			queueMicrotask(() => {
				const ids = [...this.refreshing];
				this.refreshing.clear();
				this.updateInternals?.(ids);
			});
		this.refreshing.add(id);
	}

	/** The cache mode for a run started here: `fresh` runs every node again and caches the new
	    results; otherwise it reuses them, unless the area has reuse turned off. */
	cacheMode(fresh = false): CacheMode {
		return fresh ? 'refresh' : this.reuseResults() ? 'reuse' : 'off';
	}

	/** `register`: an area's editor, which the document resets and keeps groups for. */
	constructor(doc: GraphDoc, path?: PathEntry[], register = true) {
		this.doc = doc;
		this.path = path ?? [{ group: doc.rootId, instance: null }];
		for (const p of this.path) doc.liveGroup(p.group);
		if (register) doc.views.add(this);
	}

	/** The area closed. */
	dispose(): void {
		this.doc.views.delete(this);
	}

	rootId = $derived(this.path[0].group);
	groupId = $derived(this.path[this.path.length - 1].group);
	/** The group on the canvas is linked from another workflow, the workflow is locked, or the
	    page is a wall display (docs/editors/dashboard/wall-display.md#editors-on-a-wall): it can't be
	    changed here. */
	get readonly(): boolean {
		return this.doc.locked || isLinkKey(this.groupId) || onWall();
	}
	/** Why it can't, for messages. */
	get readonlyWhy(): string {
		if (onWall()) return rpt("Workflows can't be changed on a wall display.");
		return this.doc.locked
			? rpt('This workflow is locked. Unlock it to change it.')
			: rpt("A linked group can't be changed here. Make it local to edit it.");
	}

	/** The live group on this canvas. */
	protected get live(): LiveGroup {
		return this.doc.live.get(this.groupId) ?? EMPTY;
	}

	get nodes(): GraphNode[] {
		return this.live.nodes;
	}
	set nodes(v: GraphNode[]) {
		this.live.nodes = v;
	}
	get edges(): GraphEdge[] {
		return this.live.edges;
	}
	set edges(v: GraphEdge[]) {
		this.live.edges = v;
	}
	/** Interface of the group on the canvas. */
	get iface(): GroupInterface {
		return this.live.iface;
	}
	set iface(v: GroupInterface) {
		this.live.iface = v;
	}
	/** Group definitions as JSON; entries for live groups are stale (see `GraphDoc`). */
	get groups(): Record<string, DocGroup> {
		return this.doc.groups;
	}
	set groups(v: Record<string, DocGroup>) {
		this.doc.groups = v;
	}
	/** Engine path prefix of nodes on the canvas: the instance ids entered, then "/". */
	prefix = $derived(
		this.path
			.slice(1)
			.map((p) => `${p.instance}/`)
			.join('')
	);

	/** `nodeId|handleId` for every linked socket. */
	linked = $derived(
		new Set(this.edges.flatMap((e) => [`${e.source}|${e.sourceHandle}`, `${e.target}|${e.targetHandle}`]))
	);

	/** The types of the Outputs and Group Outputs on the canvas, a line each: a string, so the Add
	    menus that offer one only while there's none are made again only when one comes or goes. */
	outputTypes = $derived(this.nodes.filter((n) => this.kindOf(n) === 'group_output').map((n) => n.data.type).join('\n'));

	isLinked(nodeId: string, handle: string): boolean {
		return this.linked.has(`${nodeId}|${handle}`);
	}

	node(id: string): GraphNode | undefined {
		return this.live.byId.get(id);
	}

	/** The zones on the canvas (`zones.ts`). */
	get zones(): Zones {
		return this.live.zones;
	}

	/** The sockets on the canvas that carry a field (`fields.ts`). */
	get fields(): Fields {
		return this.live.fields;
	}

	private resolvable(id: string): boolean {
		const n = this.node(id);
		if (!n || !nodeDef(n.data.type)) return false;
		return this.kindOf(n) !== 'group' || !!(n.data.group && this.groupIface(n.data.group));
	}

	kindOf(node: GraphNode): NodeKind | undefined {
		return nodeDef(node.data.type)?.kind;
	}

	/** Interface of a group definition (the live one if it's shown). */
	groupIface = (id: string): GroupInterface | undefined => this.doc.groupIface(id);

	sockets(id: string) {
		return this.socketsOf(this.node(id));
	}

	/** A node's sockets, from the node itself: what reads only this depends on this node alone,
	    not on every node (Svelte Flow replaces the list once per node as it measures them). */
	socketsOf(n: GraphNode | undefined) {
		if (!n) return { inputs: [], outputs: [] };
		const sockets = resolveSockets(this.pairedData(n.data), this.iface, this.groupIface, this.widgetHints);
		if (this.kindOf(n) !== 'reroute') return sockets;
		const type = socketType(this.rerouteType(n.id));
		return {
			inputs: sockets.inputs.map((s) => ({ ...s, type })),
			outputs: sockets.outputs.map((s) => ({ ...s, type }))
		};
	}

	/** A node's data as its sockets are resolved from: a zone Input's paired lists are its
	    Output's items, which it shows (docs/graph/zones/kinds.md#repeat). */
	pairedData(data: GraphNodeData): GraphNodeData {
		const def = nodeDef(data.type);
		if (!data.pair || !def?.items.some((l) => l.paired)) return data;
		const theirs = this.node(data.pair)?.data.items ?? {};
		const items = { ...data.items };
		for (const l of def.items) if (l.paired) items[l.id] = theirs[l.id] ?? [];
		return { ...data, items };
	}

	/** The other node of a zone's pair: an Input's Output, an Output's Input, if it's there. */
	pairOf(id: string): string | undefined {
		const n = this.node(id);
		const kind = n && this.kindOf(n);
		if (kind === 'zone_input') return n!.data.pair && this.node(n!.data.pair) ? n!.data.pair : undefined;
		if (kind === 'zone_output') return this.nodes.find((m) => m.data.pair === id && this.kindOf(m) === 'zone_input')?.id;
		return undefined;
	}

	/** `ids` with the other node of each zone pair among them: a pair is deleted, copied and
	    duplicated together (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor). */
	withPairs(ids: Iterable<string>): Set<string> {
		const out = new Set(ids);
		for (const id of [...out]) {
			const other = this.pairOf(id);
			if (other) out.add(other);
		}
		return out;
	}

	/** A reroute has the type of what's linked into it, through any reroutes before it, as
	    in Blender. An unlinked one is Any. */
	rerouteType(id: string): string {
		const seen = new Set<string>();
		for (let at = id; !seen.has(at); ) {
			seen.add(at);
			const e = this.edges.find((e) => e.target === at);
			const src = e && this.node(e.source);
			if (!e || !src) return 'any';
			if (this.kindOf(src) !== 'reroute') return this.socket(e.source, e.sourceHandle)?.type.id ?? 'any';
			at = src.id;
		}
		return 'any';
	}

	/** A node type's name, translated. At the top level Group Input and Group Output are Input and
	    Output: the workflow's parameters and results (docs/graph/model.md#special-nodes). */
	typeLabel(def: NodeDescriptor): string {
		if (fixedSockets(def)) return t.node(def.label, undefined, def.label_context);
		if (this.path.length === 1 && def.kind === 'group_input') return t('Input', null, 'node');
		if (this.path.length === 1 && def.kind === 'group_output') return t('Output', null, 'node');
		return t.node(def.label, undefined, def.label_context);
	}

	/** What a node's header says: its label if it has one, else its group's or type's name. */
	nodeTitle(data: GraphNodeData): string {
		if (data.ui.label) return data.ui.label;
		const def = nodeDef(data.type);
		if (!def) return t('Unknown: {type}', { type: data.type });
		if (def.kind === 'group') {
			const name = data.group && this.groups[data.group]?.name;
			if (!name) return t('Missing group: {group}', { group: data.group });
			return data.group && this.doc.missing[data.group] ? t('Missing: {name}', { name }) : name;
		}
		if (def.kind === 'preview' && data.ui.viewer) return t('Viewer', null, 'node');
		return this.typeLabel(def);
	}

	/** How an interface input's widget looks, from the inputs it's linked to inside the group
	    (`hints.ts`). */
	widgetHints = (groupId: string, socket: string): WidgetHints => widgetHints(this.doc, groupId, socket);

	socket(nodeId: string, handle: string | null | undefined): ResolvedSocket | undefined {
		return this.socketOf(this.node(nodeId), handle);
	}

	socketOf(n: GraphNode | undefined, handle: string | null | undefined): ResolvedSocket | undefined {
		if (!handle) return undefined;
		const { inputs, outputs } = this.socketsOf(n);
		return (handle.startsWith('in:') ? inputs : outputs).find((s) => s.handle === handle);
	}

	// ── Groups ───────────────────────────────────────────────────────────────

	/** The group on the canvas, as document JSON. */
	snapshot(): DocGroup {
		return canvasToGroup(this.groups[this.groupId]?.name ?? '', this.iface, this.nodes, this.edges, this.doc.scale);
	}

	/** Every group definition, up to date. Doesn't change state. */
	allGroups(): Record<string, DocGroup> {
		return this.doc.allGroups();
	}

	/** A group definition as document JSON, up to date. */
	groupDef(id: string): DocGroup | undefined {
		return this.doc.groupDef(id);
	}

	/** How many levels of the path are still there: each group entered through an instance
	    that still exists and still uses it. Another area can delete or ungroup the instance
	    this one entered through. */
	validDepth(): number {
		for (let i = 1; i < this.path.length; i++) {
			const { group, instance } = this.path[i];
			const parent = this.doc.live.get(this.path[i - 1].group);
			if (!this.groups[group] || !parent?.nodes.some((n) => n.id === instance && n.data.group === group)) return i;
		}
		return this.path.length;
	}

	// ── Nodes and links ──────────────────────────────────────────────────────

	/** Id of the first registered node type of a special kind (e.g. `group_output`). */
	findKind(kind: NodeKind): string | undefined {
		return registry.nodes.find((n) => n.kind === kind)?.id;
	}

	updateData(id: string, fn: (data: GraphNodeData) => GraphNodeData): void {
		this.nodes = this.nodes.map((n) => (n.id === id ? { ...n, data: fn(n.data) } : n));
	}

	isMulti(nodeId: string, handle: string): boolean {
		return !!this.socket(nodeId, handle)?.input?.multi;
	}

	/** The links into a multi-input socket, in order. */
	linksInto(nodeId: string, handle: string): GraphEdge[] {
		return this.live.into.get(`${nodeId}|${handle}`) ?? [];
	}

	/** Remove links that are no longer valid after a socket type or interface changed.
	    Limited to links touching `nodeId` when given. */
	dropInvalidEdges(nodeId?: string): void {
		const before = this.edges.length;
		this.edges = this.edges.filter((e) => {
			if (nodeId && e.source !== nodeId && e.target !== nodeId) return true;
			// Links on nodes we can't resolve (unknown type, missing group) are kept as-is,
			// so opening a workflow without a node pack doesn't destroy it.
			if (!this.resolvable(e.source) || !this.resolvable(e.target)) return true;
			const out = this.socket(e.source, e.sourceHandle);
			const inp = this.socket(e.target, e.targetHandle);
			return !!out && !!inp && canConvert(out.type.id, inp.type.id);
		});
		if (this.edges.length !== before) report('info', rpt('Removed links that no longer match their sockets.'));
	}
}

/* Editor state, in two parts (docs/graph/groups.md#editing-groups).

   `GraphDoc` is a workflow's graph: every group definition. A group that has been shown
   is *live*: Svelte Flow nodes and edges, shared by every area showing it, so an edit in
   one shows in the others at once (Blender's node trees are data the editors look at).
   Groups never shown stay document JSON in `groups`, whose entries for live groups are
   stale; read definitions through `allGroups()` / `groupDef()`.

   `GraphEditor` is one area's view of it: its own path into nested groups (so one area
   can be inside a group while another shows the whole workflow), and every edit
   operation, acting on the live group at the end of that path. Each node editor area has
   one (`NodeEditorBody.svelte`); components get it from context (`context.ts`).

   Classes rather than plain `$state` objects because Svelte Flow wants `nodes` and
   `edges` as `$state.raw` arrays that are replaced, never mutated.

   Linked definitions (docs/graph/groups.md#linked-workflows) sit in `groups` under their link keys
   (`lib:<workflow>:<group>`), filled in from the source's saved file (`applyLinks`), and
   are read-only: an editor whose group is linked changes nothing.

   Frames (docs/graph/model.md#node-display) don't use Svelte Flow's parent nodes: members keep
   absolute positions and name their frame in `data.parent`, and `fitFrames` fits each frame around

   `GraphEditor` is built in layers, a file each in `editor/`, each adding one job to the one
   under it: `view` (the path, the canvas and its lookups, in the `LiveGroup` of `live-group`),
   `groups`, `items`, `links` (with the interface), `nodes`, `layout` (frames and making room) and
   `edits` (reroutes, the viewer, the clipboard, dissolve and swap). Callers only ever see
   `GraphEditor`. */

import { SvelteMap } from 'svelte/reactivity';
import { report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { engineText, type EngineMessage } from '#lib/app/errors.ts';
import { listOf } from '#lib/utils/list.ts';
import { interfacePrefs } from '#lib/app/interface.svelte.ts';
import { canvasToGroup, groupToCanvas, scaledUi, type GraphEdge, type GraphNode } from './convert.svelte.ts';
import type { DocGroup, GroupInterface } from './types.ts';
import { unowned } from '#lib/utils/unowned.svelte.ts';
import { EditorView, isLinkKey, type PathEntry } from './editor/view.svelte.ts';
import { LiveGroup } from './editor/live-group.svelte.ts';
import { EditorEdits } from './editor/edits.svelte.ts';

export type { GraphEdge, GraphNode };
export { isLinkKey, LINK_PREFIX, PROMPT_PREFIX, type PathEntry, type Side } from './editor/view.svelte.ts';
export { LiveGroup } from './editor/live-group.svelte.ts';
export { type FrameEntry } from './editor/layout.svelte.ts';
export { REROUTE_SIZE } from './editor/edits.svelte.ts';

/** Drag data type for a node type dragged from the toolbar (T panel) onto the canvas. */
export const NODE_DRAG_TYPE = 'application/x-jig-node';

/** A workflow's graph: every group definition, shared by the areas showing it. */
export class GraphDoc {
	/** Group definitions as document JSON. Entries for live groups are stale. */
	groups = $state.raw<Record<string, DocGroup>>({});
	rootId = $state('root');
	/** Groups shown on a canvas, by id. They stay live until the document is replaced. */
	live = new SvelteMap<string, LiveGroup>();
	/** The live groups before `replace`, while it makes them again. */
	private kept = new Map<string, LiveGroup>();
	/** The editors (areas) looking at this document. */
	views = new Set<EditorView>();
	/** The workflow's id: a link key into it names one of its own groups. */
	workflowId = '';
	/** Linked definitions whose source couldn't be loaded, with the reason. */
	missing = $state.raw<Record<string, string>>({});
	/** The reasons' messages, to show them translated (`missingWhy`). */
	missingSaid = $state.raw<Record<string, EngineMessage>>({});
	/** The workflow is locked: every group in it is read-only (docs/graph/model.md#locked-workflows). */
	locked = $state(false);
	/** The workflow's catalogue while its root isn't an asset; an asset keeps its own
	    (docs/library/assets.md#catalogues). */
	catalogue = $state<string | null>(null);
	/** The Resolution Scale its canvases are drawn at (convert.svelte.ts): live groups' places and
	    sizes are the document's times this. */
	scale = interfacePrefs.ui_scale;

	/** Replace everything: a workflow was opened or created. Every view goes to the root. */
	reset(groups: Record<string, DocGroup>, rootId: string): void {
		this.live.clear();
		this.groups = groups;
		this.rootId = rootId;
		this.missing = {};
		this.missingSaid = {};
		this.liveGroup(rootId);
		for (const v of this.views) v.path = [{ group: rootId, instance: null }];
	}

	/** Replace the groups with another version of the same workflow (undo): areas stay in
	    the groups they're in where those still exist. */
	replace(groups: Record<string, DocGroup>, rootId: string): void {
		// Each group shown before keeps its live form, its nodes and links replaced, so Svelte
		// Flow updates the nodes and links it draws rather than drawing them all again: undoing
		// a move of 1,000 nodes took 2.5 s (QA-154).
		// A node that went into a group or came out of one (undoing Ctrl+G) keeps its size too.
		// They stay in `live` meanwhile, as taking them out and back would have everything that
		// looks one up work itself out again.
		this.kept = new Map(this.live);
		this.drawn = new Map([...this.live.values()].flatMap((g) => g.nodes.map((n): [string, GraphNode] => [n.id, n])));
		this.groups = groups;
		this.rootId = rootId;
		this.liveGroup(rootId);
		for (const v of this.views) {
			const path = this.validPath(v.path);
			if (path.length !== v.path.length || path.some((p, i) => p.group !== v.path[i].group || p.instance !== v.path[i].instance)) v.path = path;
		}
		// Those not made again aren't live.
		for (const id of this.kept.keys()) this.live.delete(id);
		this.kept.clear();
		this.drawn.clear();
	}

	/** Nodes drawn before, by id, whose sizes `liveGroup` may give the nodes it makes. */
	private drawn = new Map<string, GraphNode>();

	/** The live form of a group, made from its JSON the first time. Call from event
	    handlers and setup, not while rendering: it may change state. `drawn`: nodes drawn
	    before, elsewhere, whose sizes its nodes may take (the nodes Ctrl+G moved into it). */
	liveGroup(id: string, drawn?: GraphNode[]): LiveGroup {
		// One kept by `replace` is made again, the first time it's asked for.
		const was = this.kept.get(id);
		if (was) this.kept.delete(id);
		else {
			const have = this.live.get(id);
			if (have) return have;
		}
		const live = was ?? unowned(() => new LiveGroup());
		const { nodes, edges, iface, missing } = groupToCanvas(this.groups[id], this.scale);
		// The same interface isn't set again, which would have every node's sockets resolved again.
		if (!was || JSON.stringify($state.snapshot(was.iface)) !== JSON.stringify(iface)) live.iface = iface;
		// A node drawn before keeps its size until it's measured again, as an edit's does, when
		// nothing that lays out its sockets changed: its type, group, properties and item lists.
		// One whose ui changed keeps it too, as Ctrl+H, H, Shift+H, a panel or a width does: that
		// changes its size, which Svelte Flow measures again, handles and all, when it's next drawn,
		// and one drawn now asks for its handles itself. Without one, Svelte Flow hides a node until
		// it's measured, and showing it restyles everything in it, and draws its links again:
		// twice over every node for 1,000 nodes (QA-154), and undoing Ctrl+H on them 3.0 s (H189).
		// And one whose data is the same keeps its data, so what's drawn from that isn't worked
		// out again: undoing a move of 1,000 nodes resolved every node's and link's sockets.
		const before = drawn ? new Map(drawn.map((n) => [n.id, n])) : this.drawn;
		// No item lists is the same as empty ones: the document leaves empty ones out.
		const items = (n: GraphNode) => (n.data.items && Object.keys(n.data.items).length ? n.data.items : null);
		const shape = (n: GraphNode) => JSON.stringify([n.data.type, n.data.group, n.data.properties, items(n)]);
		const same = (a: GraphNode, b: GraphNode) => JSON.stringify({ ...a.data, items: items(a) }) === JSON.stringify({ ...b.data, items: items(b) });
		const sized = (n: GraphNode) => {
			const old = was?.byId.get(n.id) ?? before.get(n.id);
			if (!old) return n;
			const data = same(old, n) ? old.data : n.data;
			return old.measured && shape(old) === shape(n) ? { ...n, data, measured: old.measured } : { ...n, data };
		};
		live.nodes = was || before.size ? nodes.map(sized) : nodes;
		// The same links aren't set again either, which would have every link work out its zone,
		// field and place again.
		const unchanged = was && was.edges.length === edges.length && was.edges.every((e, i) => JSON.stringify(e) === JSON.stringify(edges[i]));
		if (!unchanged) live.edges = edges;
		live.annotations = this.groups[id]?.annotations ?? [];
		this.live.set(id, live);
		// Interfaces of nested groups may have changed since this group was last shown.
		if (!isLinkKey(id)) this.editorFor(id).dropInvalidEdges();
		if (missing.length) report('warning', rpt('Unknown node types: {types}', { types: listOf(missing) }));
		return live;
	}

	/** As much of a saved path as still holds: groups that exist, each entered through an
	    instance of it in the group before. Makes the groups on it live. */
	validPath(saved: PathEntry[] | undefined): PathEntry[] {
		const path: PathEntry[] = [{ group: this.rootId, instance: null }];
		for (const entry of saved?.slice(1) ?? []) {
			const parent = this.liveGroup(path[path.length - 1].group);
			if (!this.groups[entry.group] || !parent.nodes.some((n) => n.id === entry.instance && n.data.group === entry.group)) break;
			this.liveGroup(entry.group);
			path.push({ group: entry.group, instance: entry.instance });
		}
		return path;
	}

	/** An editor for a group outside any area, for edits a change elsewhere causes. */
	editorFor(id: string): GraphEditor {
		const path: PathEntry[] = [{ group: this.rootId, instance: null }];
		if (id !== this.rootId) path.push({ group: id, instance: null });
		return new GraphEditor(this, path, false);
	}

	/** A group definition as document JSON, up to date. */
	groupDef(id: string): DocGroup | undefined {
		const live = this.live.get(id);
		const def = this.groups[id];
		if (!live || !def) return def;
		const { annotations: _, ...rest } = def;
		const strokes = live.annotations;
		return { ...rest, ...canvasToGroup(def.name, live.iface, live.nodes, live.edges, this.scale), ...(strokes.length ? { annotations: strokes } : {}) };
	}

	/** Why a linked definition's contents aren't here (its source is missing, or it hasn't
	    been loaded yet), or null if they are. Copying it (Make Local, ungroup) needs them. */
	linkProblem(id: string): string | null {
		return this.missingWhy(id) ?? (this.groups[id]?.nodes.length ? null : rpt('it is still loading'));
	}

	/** Why a linked definition's source couldn't be loaded, in the language shown, or null. */
	missingWhy(id: string): string | null {
		return this.missing[id] ? engineText(this.missing[id], this.missingSaid[id], t.engine) : null;
	}

	/** Link keys in the document: the linked definitions to fill in. */
	linkKeys(): string[] {
		return Object.keys(this.groups).filter(isLinkKey);
	}

	/** Fill in linked definitions from their sources' saved files (`/api/links`). Areas
	    showing one see the new contents; links on instances to sockets that went are
	    dropped. */
	applyLinks(found: Record<string, DocGroup>, missing: Record<string, string>, said: Record<string, EngineMessage> = {}): void {
		this.groups = { ...this.groups, ...found };
		this.missing = missing;
		this.missingSaid = said;
		for (const [id, live] of this.live) {
			if (!found[id]) continue;
			const { nodes, edges, iface } = groupToCanvas(found[id], this.scale);
			const selected = new Set(live.nodes.filter((n) => n.selected).map((n) => n.id));
			live.iface = iface;
			live.nodes = nodes.map((n) => (selected.has(n.id) ? { ...n, selected: true } : n));
			live.edges = edges;
			live.annotations = found[id].annotations ?? [];
		}
		for (const id of this.live.keys()) if (!isLinkKey(id)) this.editorFor(id).dropInvalidEdges();
	}

	/** Draw the live groups at another Resolution Scale: every place and kept size times the
	    change, so the document they make is the same. */
	rescale(scale: number): void {
		const by = scale / this.scale;
		if (by === 1) return;
		this.scale = scale;
		for (const live of this.live.values()) {
			live.nodes = live.nodes.map((n) => ({
				...n,
				position: { x: n.position.x * by, y: n.position.y * by },
				data: { ...n.data, ui: scaledUi(n.data.ui, (v) => v * by) },
				...(n.width !== undefined ? { width: n.width * by } : {}),
				...(n.height !== undefined ? { height: n.height * by } : {})
			}));
		}
	}

	/** Every group definition, up to date. Doesn't change state. */
	allGroups(): Record<string, DocGroup> {
		const out = { ...this.groups };
		for (const id of this.live.keys()) {
			const def = this.groupDef(id);
			if (def) out[id] = def;
		}
		return out;
	}

	/** Read everything `allGroups()` and the views' paths are made of, without building
	    anything: an effect that calls this runs again on any change to the document, at the
	    cost of a read per group rather than a conversion of every node. Keep it in step with
	    what `allGroups()` reads. */
	track(): void {
		void this.groups;
		void this.rootId;
		void this.locked;
		void this.catalogue;
		for (const live of this.live.values()) {
			void live.nodes;
			void live.edges;
			void live.annotations;
			$state.snapshot(live.iface);
		}
		for (const view of this.views) void view.path;
	}

	/** Interface of a group definition (the live one if it's shown; one `replace` has yet to
	    make again holds the version before, so the definition's). */
	groupIface = (id: string): GroupInterface | undefined => (this.kept.has(id) ? undefined : this.live.get(id)?.iface) ?? this.groups[id]?.interface;

	/** Instances of `defId` in a group, by node id. */
	private instancesIn(gid: string, defId: string): string[] {
		const live = this.live.get(gid);
		if (live) return live.nodes.filter((n) => n.data.group === defId).map((n) => n.id);
		return (this.groups[gid]?.nodes ?? []).filter((n) => n.group === defId).map((n) => n.id);
	}

	/** Group instance nodes referencing `defId`, across every group (Blender's user count). */
	userCount(defId: string): number {
		let count = 0;
		for (const gid of Object.keys(this.groups)) count += this.instancesIn(gid, defId).length;
		return count;
	}

	/** Groups that hold an instance of `defId`. */
	usersOf(defId: string): string[] {
		return Object.keys(this.groups).filter((gid) => this.instancesIn(gid, defId).length);
	}
}

/** One area's editor of a workflow's graph: its path into nested groups, and every edit, on the
    live group at the end of it. */
export class GraphEditor extends EditorEdits {}

/* `GraphEditor`'s groups (../editor.svelte.ts): a group's name, icon and asset, a workflow's usage
   (docs/ai/agents/behaviours.md), and which groups can go in which. */

import { report } from '#lib/app/engine.svelte.ts';
import {
	agentInputType,
	agentOutputType,
	canConvert,
	fixedIds,
	fixedSockets,
	inHandle,
	nodeDef,
	outHandle,
	registry
} from '../registry.svelte.ts';
import { canvasNode, type GraphEdge, type GraphNode, uid } from '../convert.svelte.ts';
import type { AssetMeta, GroupInterface, InterfaceSocket } from '../types.ts';
import { graphOf } from './hints.ts';
import { EditorView, isLinkKey, type Side } from './view.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';

/** Group definitions: names, icons, assets, usage, and which may go where. */
export class EditorGroups extends EditorView {
	setGroupName(id: string, name: string): void {
		this.groups = { ...this.groups, [id]: { ...this.groups[id], name } };
	}

	// ── Usage (docs/ai/agents/behaviours.md) ────────────────────────────

	/** What the group on the canvas is for: a behaviour's root says `behaviour`. */
	get usage(): 'workflow' | 'behaviour' {
		return this.groups[this.groupId]?.usage === 'behaviour' ? 'behaviour' : 'workflow';
	}

	/** An interface socket that's a behaviour's fixed one: it can't be renamed, retyped,
	    moved or removed. */
	isFixed(side: Side, id: string): boolean {
		return this.usage === 'behaviour' && fixedIds(side).has(id);
	}

	/** Make the workflow a behaviour, or an ordinary one again. To a behaviour, its
	    interface gets the fixed sockets first, an Agent Input joins the Group Input, and an Agent
	    Output beside the Group Output takes the links that fit (a string for the Reply, a
	    conversation for the History); the other outputs stay the Group Output's, and with none
	    left it goes. Back again, the fixed sockets become ordinary ones, Agent Input a Group
	    Input, and both outputs one Group Output, with their links. Only at the top level. */
	setUsage(usage: 'workflow' | 'behaviour'): void {
		const id = this.groupId;
		const g = this.groups[id];
		if (!g || this.readonly || this.path.length !== 1 || this.usage === usage) return;
		const ain = agentInputType();
		const aout = agentOutputType();
		const gin = registry.nodes.find((n) => n.kind === 'group_input' && !fixedSockets(n));
		const gout = registry.nodes.find((n) => n.kind === 'group_output' && !fixedSockets(n));
		if (!ain || !aout || !gin || !gout) {
			report('error', rpt('This engine has no Agent Input and Agent Output nodes.'));
			return;
		}
		const sock = (s: { id: string; name: string; type: string | null; description?: string }): InterfaceSocket => ({
			id: s.id,
			name: s.name,
			type: s.type ?? 'any',
			...(s.description ? { description: s.description } : {})
		});
		const outputs = this.nodes.filter((n) => this.kindOf(n) === 'group_output');
		const inputs = this.nodes.filter((n) => this.kindOf(n) === 'group_input');
		const at = (outputs.find((n) => fixedSockets(nodeDef(n.data.type))) ?? outputs[0])?.position ?? { x: 300, y: 0 };
		const gone = new Set<string>(); // output nodes replaced
		const into = new Map<string, { node: string; handle: string }>(); // `<node>|<handle>` a link goes into → where it goes now
		const handles = new Map<string, string>(); // `<node>|<handle>` a link comes from → new handle
		let nodes: GraphNode[];
		let iface: GroupInterface;

		if (usage === 'behaviour') {
			const fixedIn = ain.outputs.map(sock);
			const fixedOut = aout.inputs.map(sock);
			const taken = new Set(fixedIn.map((s) => s.id));
			// The outputs that fit the Reply and the History, by type, move to the Agent Output.
			const free = [...this.iface.outputs];
			const moved: [string, string][] = [];
			for (const f of fixedOut) {
				const i = free.findIndex((s) => s.type === f.type);
				const j = i >= 0 ? i : free.findIndex((s) => canConvert(s.type, f.type));
				if (j < 0) continue;
				moved.push([free[j].id, f.id]);
				free.splice(j, 1);
			}
			iface = { inputs: [...fixedIn, ...this.iface.inputs.filter((s) => !taken.has(s.id))], outputs: [...fixedOut, ...free] };
			// The rest stay on the Group Output as the behaviour's own; with none, it goes.
			const keep = free.length ? outputs[0] : undefined;
			const out = canvasNode(uid('n'), keep ? { x: at.x, y: at.y - 160 } : at, { type: aout.id, values: {}, properties: {}, ui: {} });
			for (const o of outputs) {
				for (const [from, to] of moved) into.set(`${o.id}|${inHandle(from)}`, { node: out.id, handle: inHandle(to) });
				if (o === keep) continue;
				gone.add(o.id);
				if (keep) for (const s of free) into.set(`${o.id}|${inHandle(s.id)}`, { node: keep.id, handle: inHandle(s.id) });
			}
			const left = Math.min(...this.nodes.map((n) => n.position.x), at.x) - 320;
			const top = inputs[0] ? inputs[0].position.y - 280 : 0;
			const input = canvasNode(uid('n'), { x: inputs[0]?.position.x ?? left, y: top }, { type: ain.id, values: {}, properties: {}, ui: {} });
			nodes = [...this.nodes.filter((n) => !gone.has(n.id)), input, out];
		} else {
			// The fixed sockets become ordinary ones, with ids of their own.
			const ids = new Map<string, string>();
			const plain = (s: InterfaceSocket, side: Side): InterfaceSocket => {
				if (!fixedIds(side).has(s.id)) return s;
				const fresh = uid(side === 'inputs' ? 'si' : 'so');
				ids.set(`${side}|${s.id}`, fresh);
				return { ...s, id: fresh };
			};
			iface = { inputs: this.iface.inputs.map((s) => plain(s, 'inputs')), outputs: this.iface.outputs.map((s) => plain(s, 'outputs')) };
			// Agent Output and Group Output become one Group Output.
			const out = canvasNode(uid('n'), at, { type: gout.id, values: {}, properties: {}, ui: {} });
			for (const o of outputs) {
				gone.add(o.id);
				for (const s of this.iface.outputs) {
					const fresh = ids.get(`outputs|${s.id}`);
					into.set(`${o.id}|${inHandle(s.id)}`, { node: out.id, handle: inHandle(fresh ?? s.id) });
				}
			}
			nodes = this.nodes.filter((n) => !gone.has(n.id)).map((n) => {
				if (!fixedSockets(nodeDef(n.data.type)) || this.kindOf(n) !== 'group_input') return n;
				for (const s of this.iface.inputs) {
					const fresh = ids.get(`inputs|${s.id}`);
					if (fresh) handles.set(`${n.id}|${outHandle(s.id)}`, outHandle(fresh));
				}
				return { ...n, data: { ...n.data, type: gin.id } };
			});
			nodes = [...nodes, out];
		}
		const edges: GraphEdge[] = [];
		for (const e of this.edges) {
			const to = into.get(`${e.target}|${e.targetHandle}`);
			if (gone.has(e.target) && !to) continue; // a link into an output that doesn't fit
			const sh = handles.get(`${e.source}|${e.sourceHandle}`) ?? e.sourceHandle;
			edges.push({ ...e, target: to?.node ?? e.target, targetHandle: to?.handle ?? e.targetHandle, sourceHandle: sh });
		}
		this.iface = iface;
		this.nodes = nodes.map((n) => (n.selected ? { ...n, selected: false } : n));
		this.edges = edges;
		const { usage: _, ...rest } = g;
		this.groups = { ...this.groups, [id]: usage === 'behaviour' ? { ...rest, usage } : rest };
		this.dropInvalidEdges();
	}

	/** The icon a group's instances show in their headers, and its colour; empty for the group
	    icon and the header's text. */
	setGroupIcon(id: string, icon: string, colour = ''): void {
		const g = this.groups[id];
		if (!g || isLinkKey(id)) return;
		const { icon: _, icon_colour: __, ...rest } = g;
		this.groups = { ...this.groups, [id]: { ...rest, ...(icon ? { icon } : {}), ...(colour ? { icon_colour: colour } : {}) } };
	}

	/** Mark a group as an asset with this metadata, or clear it (null) (docs/library/assets.md). */
	setAsset(id: string, asset: AssetMeta | null): void {
		const g = this.groups[id];
		if (!g || isLinkKey(id)) return;
		const { asset: _, ...rest } = g;
		// The root's catalogue moves into its asset's metadata and back, so it's kept in one place.
		if (id === this.doc.rootId) {
			if (asset && !g.asset && !asset.catalogue && this.doc.catalogue) asset = { ...asset, catalogue: this.doc.catalogue };
			this.doc.catalogue = asset ? null : (g.asset?.catalogue ?? this.doc.catalogue);
		}
		this.groups = { ...this.groups, [id]: asset ? { ...rest, asset } : rest };
	}


	/** Group instance nodes referencing `defId`, across every group (Blender's user count). */
	userCount(defId: string): number {
		return this.doc.userCount(defId);
	}


	/** Does group `outer` contain an instance of `inner`, at any depth? Iterative. */
	contains(outer: string, inner: string): boolean {
		const stack = [outer];
		const seen = new Set<string>();
		while (stack.length) {
			const gid = stack.pop()!;
			if (seen.has(gid)) continue;
			seen.add(gid);
			for (const n of graphOf(this.doc, gid)?.nodes ?? []) {
				if (!n.group) continue;
				if (n.group === inner) return true;
				stack.push(n.group);
			}
		}
		return false;
	}

	/** Whether `key` links a group of this very workflow, as its saved file has it: an instance of
	    it would put the workflow inside itself, which the engine refuses to save. The workflow's
	    own groups are added as local instances instead. */
	linksSelf(key: string): boolean {
		return key.startsWith(`lib:${this.doc.workflowId}:`);
	}

	/** Local groups that may be added to the canvas group without making it contain itself.
	    Linked ones are added from their assets. */
	insertableGroups(): { id: string; name: string }[] {
		return Object.entries(this.groups)
			.filter(([id]) => !isLinkKey(id) && id !== this.rootId && id !== this.groupId && !this.contains(id, this.groupId))
			.map(([id, g]) => ({ id, name: g.name }))
			.sort((a, b) => a.name.localeCompare(b.name));
	}

	/** "NodeGroup", "NodeGroup.001", … as in Blender. */
	uniqueGroupName(base: string): string {
		const stem = base.replace(/\.\d{3}$/, '');
		// Local names only: a local copy may share its name with what it was linked from.
		const taken = new Set(Object.entries(this.groups).filter(([id]) => !isLinkKey(id)).map(([, g]) => g.name));
		if (!taken.has(stem)) return stem;
		for (let i = 1; ; i++) {
			const name = `${stem}.${String(i).padStart(3, '0')}`;
			if (!taken.has(name)) return name;
		}
	}
}

/* `GraphEditor`'s nodes (../editor.svelte.ts): adding a node, a group or an asset, its values,
   properties and display, and Blender's toggles and selection. */

import { report } from '#lib/app/engine.svelte.ts';
import type { XYPosition } from '@xyflow/svelte';
import { tick } from 'svelte';
import { fixedSockets, inHandle, nodeDef, outHandle } from '../registry.svelte.ts';
import { canvasNode, type GraphEdge, type GraphNode, uid } from '../convert.svelte.ts';
import type { AssetSummary, GraphNodeData, GroupInterface, NodeDescriptor, NodeUI } from '../types.ts';
import { PROMPT_PREFIX, without } from './view.svelte.ts';
import { EditorLinks } from './links.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { panelOpen, withPanel } from '../panels.ts';

/** How far right of a zone's Input the Add menu puts its Output, in document units. */
const ZONE_GAP = 360;

/** Adding nodes and changing what's on them. */
export class EditorNodes extends EditorLinks {
	addNode(type: string, position: XYPosition, extra: Partial<GraphNodeData> = {}): GraphNode | null {
		const def = nodeDef(type);
		if (!def || this.readonly) return null;
		// One of each output: a behaviour's Agent Output sits beside its Group Output.
		if (def.kind === 'group_output' && this.nodes.some((n) => n.data.type === type)) {
			report(
				'warning',
				fixedSockets(def)
					? rpt('A behaviour has one Agent Output.')
					: this.path.length === 1
						? rpt('A workflow can only have one Output.')
						: rpt('A group can only have one Group Output.')
			);
			return null;
		}
		if (fixedSockets(def) && this.usage !== 'behaviour') {
			report('warning', rpt('{node} only works in a behaviour: set its usage to Behaviour in the sidebar\'s Workflow tab.', { node: t.node(def.label) }));
			return null;
		}
		const properties = Object.fromEntries(def.properties.map((p) => [p.id, p.default]));
		const node: GraphNode = {
			...canvasNode(uid('n'), position, {
				type,
				values: {},
				properties,
				ui: {},
				...this.startingItems(def, properties),
				...extra
			}),
			selected: true
		};
		this.nodes = [...this.nodes.map((n) => (n.selected ? { ...n, selected: false } : n)), node];
		this.followDefaults(node.id, def);
		if (def.kind === 'zone_input' && !extra.pair) this.addPair(node.id, def);
		return this.node(node.id) ?? node;
	}

	/** A zone Input's Output, to its right with room for a body between, selected with it: the
	    pair the Add menu places (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor). Each
	    carried item is linked through, from the Input to the Output, and each gathered one from the
	    Input's first output (For Each's Element). */
	private addPair(inputId: string, def: NodeDescriptor): void {
		const out = def.pair ? nodeDef(def.pair) : undefined;
		const input = this.node(inputId);
		if (!out || !input) return;
		const properties = Object.fromEntries(out.properties.map((p) => [p.id, p.default]));
		const at = { x: input.position.x + ZONE_GAP * this.doc.scale, y: input.position.y };
		const output: GraphNode = {
			...canvasNode(uid('n'), at, { type: out.id, values: {}, properties, ui: {}, ...this.startingItems(out, properties) }),
			selected: true
		};
		this.nodes = [...this.nodes.map((n) => (n.id === inputId ? { ...n, data: { ...n.data, pair: output.id } } : n)), output];
		const links: GraphEdge[] = [];
		const first = def.outputs[0];
		for (const list of out.items) {
			for (const it of output.data.items?.[list.id] ?? []) {
				const from = list.carries ? it.id : list.gathers && first ? first.id : null;
				if (from) links.push({ id: uid('l'), type: 'socket', source: inputId, sourceHandle: outHandle(from), target: output.id, targetHandle: inHandle(it.id) });
			}
		}
		// The handles exist once both are drawn and measured: link them a frame later.
		if (links.length) tick().then(() => requestAnimationFrame(() => (this.edges = [...this.edges, ...links])));
	}

	addGroupInstance(defId: string, position: XYPosition): GraphNode | null {
		const type = this.findKind('group');
		if (!type || !this.insertableGroups().some((g) => g.id === defId)) return null;
		return this.addNode(type, position, { group: defId });
	}

	/** Whether an asset can go on this canvas: one of this workflow's own groups if it can
	    be inserted, else a saved asset that doesn't link back to this workflow. */
	canAddAsset(asset: Pick<AssetSummary, 'key' | 'workflow' | 'group' | 'uses'>): boolean {
		if (this.readonly) return false;
		if (asset.workflow.id === this.doc.workflowId) {
			return asset.group === this.rootId ? false : this.insertableGroups().some((g) => g.id === asset.group);
		}
		if (asset.uses.includes(this.doc.workflowId)) return false;
		return !this.groups[asset.key] || !this.contains(asset.key, this.groupId);
	}

	/** Add an asset: a linked instance (docs/graph/groups.md#linked-workflows), or a local instance
	    for one of this workflow's own groups. A new link starts from what the asset index knows
	    (name and interface); its contents come with the next `Workflow.resolveLinks`. */
	addAsset(asset: AssetSummary, position: XYPosition): GraphNode | null {
		const type = this.findKind('group');
		if (!type || !this.canAddAsset(asset)) return null;
		if (asset.workflow.id === this.doc.workflowId) return this.addGroupInstance(asset.group, position);
		if (!this.groups[asset.key]) {
			this.groups = {
				...this.groups,
				[asset.key]: {
					name: asset.name,
					// The library's state is a proxy, which structuredClone can't copy.
					interface: $state.snapshot(asset.interface) as GroupInterface,
					nodes: [],
					links: [],
					link: { workflow: asset.workflow.id, group: asset.group }
				}
			};
		}
		return this.addNode(type, position, { group: asset.key });
	}

	/** Add a prompt asset: a linked instance whose sockets are its variables. Its contents (Group
	    Input → Format String → Group Output) come with the next `Workflow.resolveLinks`. */
	addPrompt(prompt: { key: string; name: string; interface: GroupInterface; icon?: string }, position: XYPosition): GraphNode | null {
		const type = this.findKind('group');
		if (!type || this.readonly) return null;
		if (!this.groups[prompt.key]) {
			this.groups = {
				...this.groups,
				[prompt.key]: {
					name: prompt.name,
					interface: $state.snapshot(prompt.interface) as GroupInterface,
					nodes: [],
					links: [],
					icon: prompt.icon ?? null,
					link: { prompt: prompt.key.slice(PROMPT_PREFIX.length) }
				}
			};
		}
		return this.addNode(type, position, { group: prompt.key });
	}

	/** Add an asset library's workflow group or prompt: a linked instance by its library key
	    (docs/library/assets.md#asset-libraries), its contents with the next `resolveLinks`. */
	addLibraryAsset(item: { key: string; type: string; id: string; library: string; name: string; group?: string; icon?: string; interface?: GroupInterface }, position: XYPosition): GraphNode | null {
		const type = this.findKind('group');
		if (!type || this.readonly || !item.interface) return null;
		if (!this.groups[item.key]) {
			const link = item.type === 'prompt' ? { prompt: item.id, library: item.library } : { workflow: item.id, group: item.group ?? 'root', library: item.library };
			this.groups = {
				...this.groups,
				[item.key]: {
					name: item.name,
					interface: $state.snapshot(item.interface) as GroupInterface,
					nodes: [],
					links: [],
					...(item.type === 'prompt' ? { icon: item.icon ?? null } : {}),
					link
				}
			};
		}
		return this.addNode(type, position, { group: item.key });
	}

	setValue(id: string, input: string, value: unknown): void {
		this.updateData(id, (d) => ({ ...d, values: { ...d.values, [input]: value } }));
		if (typeof value === 'string') this.followText(id, input, value);
	}

	setProperty(id: string, property: string, value: string): void {
		const def = this.node(id) && nodeDef(this.node(id)!.data.type);
		// Inputs whose type follows this property lose their old-typed widget values, and so do
		// the items of a list it types, which take its value.
		const lists = new Set(def?.items.filter((l) => l.type_from === property).map((l) => l.id));
		this.updateData(id, (d) => {
			const items = Object.fromEntries(
				Object.entries(d.items ?? {}).map(([l, its]) => [l, lists.has(l) ? its.map((it) => ({ ...it, type: value })) : its])
			);
			const retyped = new Set([
				...(def?.inputs.filter((i) => i.type_from === property).map((i) => i.id) ?? []),
				...[...lists].flatMap((l) => (d.items?.[l] ?? []).map((it) => it.id))
			]);
			return {
				...d,
				properties: { ...d.properties, [property]: value },
				values: Object.fromEntries(Object.entries(d.values).filter(([k]) => !retyped.has(k))),
				...(d.items ? { items } : {})
			};
		});
		this.dropInvalidEdges(id);
	}

	/** Panels opened or folded in a group that can't be changed: this area's alone, not saved. */
	panelView = $state<Record<string, Record<string, boolean>>>({});

	/** Whether a node's panel is open (docs/graph/nodes/menus-and-panels.md#panels). */
	isPanelOpen(id: string, data: GraphNodeData, panel: string): boolean {
		return panelOpen(data, panel, this.panelView[id]);
	}

	/** Open or fold a node's panel: saved with the node, as Blender keeps it, or only in this area
	    in a group that can't be changed. */
	togglePanel(id: string, panel: string): void {
		const n = this.node(id);
		if (!n) return;
		const to = !this.isPanelOpen(id, n.data, panel);
		if (this.readonly) this.panelView[id] = { ...this.panelView[id], [panel]: to };
		else this.setUI(id, 'panels', withPanel(n.data.ui.panels, panel, to));
	}

	setUI<K extends keyof NodeUI>(id: string, key: K, value: NodeUI[K]): void {
		this.updateData(id, (d) => ({ ...d, ui: value === undefined ? (without(d.ui as Record<string, unknown>, key) as NodeUI) : { ...d.ui, [key]: value } }));
	}

	/** A node widened from a side edge: its width (none for the default), and where its left edge
	    now is when that was the one dragged. */
	resizeNode(id: string, width: number | undefined, x?: number): void {
		this.nodes = this.nodes.map((n) => {
			if (n.id !== id) return n;
			const ui = width === undefined ? (without(n.data.ui as Record<string, unknown>, 'width') as NodeUI) : { ...n.data.ui, width };
			return { ...n, position: x === undefined ? n.position : { ...n.position, x }, data: { ...n.data, ui } };
		});
	}

	/** Blender's toggle rule: if any selected node lacks the flag, set it on all; else clear all. */
	toggleUI(key: keyof NodeUI): void {
		const selected = this.nodes.filter((n) => n.selected);
		if (!selected.length) return;
		const value = selected.some((n) => !n.data.ui[key]);
		// Off is as a node without the flag, so turning it off leaves none, and on then off is no
		// change to save.
		const flagged = (ui: NodeUI): NodeUI => (value ? { ...ui, [key]: true } : (without(ui as Record<string, unknown>, key) as NodeUI));
		this.nodes = this.nodes.map((n) => (n.selected && !!n.data.ui[key] !== value ? { ...n, data: { ...n.data, ui: flagged(n.data.ui) } } : n));
	}

	/** Whether a node's output preview shows (`NodeUI.preview`): a Preview node's unless folded,
	    others' only once unfolded. */
	previewOpen(node: GraphNode): boolean {
		return node.data.ui.preview ?? this.kindOf(node) === 'preview';
	}

	/** Blender's Shift+H: fold or unfold the selected nodes' previews, all the same way (unfolded
	    if any is folded). */
	togglePreview(): void {
		const selected = this.nodes.filter((n) => n.selected && n.type !== 'reroute' && n.type !== 'frame');
		if (!selected.length) return;
		const value = selected.some((n) => !this.previewOpen(n));
		const ids = new Set(selected.map((n) => n.id));
		this.nodes = this.nodes.map((n) => (ids.has(n.id) ? { ...n, data: { ...n.data, ui: { ...n.data.ui, preview: value } } } : n));
	}

	/** Nodes that can be muted: ones that run, and either node of a zone, which mutes the zone
	    (docs/graph/zones/how-zones-run.md#groups-and-nesting). Layout nodes and Group Input/Output
	    can't. */
	canMute(node: GraphNode): boolean {
		const kind = this.kindOf(node);
		return kind === 'node' || kind === 'group' || kind === 'preview' || kind === 'zone_input' || kind === 'zone_output';
	}

	/** Blender's M: mute or unmute the selected nodes (same toggle rule as above). */
	toggleMute(): void {
		const selected = new Set(this.nodes.filter((n) => n.selected && this.canMute(n)).map((n) => n.id));
		if (!selected.size) return;
		const mute = this.nodes.some((n) => selected.has(n.id) && !n.data.mute);
		this.nodes = this.nodes.map((n) => {
			if (!selected.has(n.id)) return n;
			const { mute: _, ...data } = n.data;
			return { ...n, data: mute ? { ...data, mute: true } : data };
		});
	}

	/** Blender's click on a node already in the selection, released without a drag: it becomes the
	 * only selected node (QA-59). */
	selectOnly(id: string): void {
		this.nodes = this.nodes.map((n) => (!!n.selected === (n.id === id) ? n : { ...n, selected: n.id === id }));
		this.edges = this.edges.map((e) => (e.selected ? { ...e, selected: false } : e));
	}

	/** Blender's A (select all), Alt+A (none) and Ctrl+I (invert). */
	select(mode: 'all' | 'none' | 'invert'): void {
		this.nodes = this.nodes.map((n) => {
			const selected = mode === 'all' || (mode === 'invert' && !n.selected);
			return !!n.selected === selected ? n : { ...n, selected };
		});
		if (mode !== 'invert') this.edges = this.edges.map((e) => (e.selected ? { ...e, selected: false } : e));
	}
}

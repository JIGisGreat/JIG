/* `GraphEditor`'s group interface (../editor.svelte.ts, docs/graph/model.md#special-nodes): its
   sockets and panels, added, changed, put in place, duplicated and removed, as the sidebar's
   tree lists them (../interface-tree.ts, docs/graph/groups.md#the-interface). */

import { inHandle, outHandle } from '../registry.svelte.ts';
import { uid } from '../convert.svelte.ts';
import { type IfaceItem, newSocketPlace, orderedSide, placePanel, placeSocket } from '../interface-tree.ts';
import type { DocGroup, InterfaceSocket, NodeKind, PanelDescriptor } from '../types.ts';
import type { Side } from './view.svelte.ts';
import { EditorItems } from './items.svelte.ts';
import { newName } from '#lib/i18n/i18n.svelte.ts';

/** The interface's sockets and panels. */
export class EditorInterface extends EditorItems {
	/** The item selected in the sidebar's tree, per group, this area's alone. */
	#active = $state<Record<string, IfaceItem | null>>({});
	/** The panels folded in the sidebar's tree, per group. */
	#folded = $state<Record<string, string[]>>({});

	get interfaceActive(): IfaceItem | null {
		return this.#active[this.groupId] ?? null;
	}
	set interfaceActive(item: IfaceItem | null) {
		this.#active[this.groupId] = item;
	}

	get interfaceFolded(): ReadonlySet<string> {
		return new Set(this.#folded[this.groupId] ?? []);
	}

	foldInterfacePanel(id: string): void {
		const now = this.#folded[this.groupId] ?? [];
		this.#folded[this.groupId] = now.includes(id) ? now.filter((p) => p !== id) : [...now, id];
	}

	// ── Sockets ──────────────────────────────────────────────────────────────

	/** "String", then "String.001", "String.002"…: a second socket of a side with the same name, as
	    Blender names duplicates, so the Group tab and Info don't list identical rows (QA-20b). */
	uniqueSocketName(side: Side, base: string): string {
		const taken = new Set(this.iface[side].map((s) => s.name));
		if (!taken.has(base)) return base;
		const stem = base.replace(/\.\d{3}$/, '');
		for (let i = 1; ; i++) {
			const name = `${stem}.${String(i).padStart(3, '0')}`;
			if (!taken.has(name)) return name;
		}
	}

	addInterfaceSocket(side: Side, type = 'float', name?: string): InterfaceSocket {
		const sock: InterfaceSocket = {
			id: uid(side === 'inputs' ? 'si' : 'so'),
			name: this.uniqueSocketName(side, name ?? (side === 'inputs' ? newName('Input') : newName('Output'))),
			type
		};
		this.iface[side].push(sock);
		// The new socket is the one selected in the sidebar's tree, as in Blender.
		this.interfaceActive = { kind: 'socket', side, id: sock.id };
		return sock;
	}

	/** + in the sidebar's tree: a new socket where the selected item says (`newSocketPlace`),
	    selected. */
	addInterfaceSocketAt(side: Side): InterfaceSocket | null {
		if (this.readonly) return null;
		const at = newSocketPlace(this.iface, side, this.interfaceActive);
		const sock = this.addInterfaceSocket(side);
		this.placeInterfaceSocket(side, sock.id, at);
		return sock;
	}

	updateInterfaceSocket(side: Side, id: string, patch: Partial<Omit<InterfaceSocket, 'id'>>): void {
		const sock = this.iface[side].find((s) => s.id === id);
		if (!sock) return;
		// A behaviour's fixed sockets keep their names and types; only their defaults change.
		if (this.isFixed(side, id)) patch = { default: patch.default };
		const retyped = patch.type !== undefined && patch.type !== sock.type;
		if ('panel' in patch) {
			this.placeInterfaceSocket(side, id, { panel: patch.panel, index: Infinity });
			delete patch.panel;
		}
		Object.assign(sock, patch);
		if (retyped) this.tidyPanels();
		if (retyped) {
			sock.default = undefined;
			this.dropInvalidEdges();
			// Links to instances of this group elsewhere may no longer fit.
			for (const gid of this.doc.usersOf(this.groupId)) {
				if (this.doc.live.has(gid)) this.doc.editorFor(gid).dropInvalidEdges();
			}
		}
	}

	/** Put a socket in a panel (or none) at a place among that panel's sockets of its side. Its
	    id stays, so its links and instances' links do too. */
	placeInterfaceSocket(side: Side, id: string, at: { panel: string | undefined; index: number }): void {
		if (this.readonly || this.isFixed(side, id)) return;
		this.iface[side] = placeSocket(this.iface, side, id, at, (s) => this.isFixed(side, s));
		this.tidyPanels();
	}

	/** Remove an interface socket, and every link to it: inside this group, and on all
	    instances of it elsewhere (docs/graph/groups.md#definitions-and-instances). */
	removeInterfaceSocket(side: Side, id: string): void {
		if (this.isFixed(side, id)) return;
		this.iface[side] = this.iface[side].filter((s) => s.id !== id);
		const ioKind: NodeKind = side === 'inputs' ? 'group_input' : 'group_output';
		const handle = side === 'inputs' ? outHandle(id) : inHandle(id);
		const io = new Set(this.nodes.filter((n) => this.kindOf(n) === ioKind).map((n) => n.id));
		this.edges = this.edges.filter(
			(e) => !(io.has(e.source) && e.sourceHandle === handle) && !(io.has(e.target) && e.targetHandle === handle)
		);
		const groups: Record<string, DocGroup> = {};
		for (const [gid, g] of Object.entries(this.groups)) {
			const live = this.doc.live.get(gid);
			if (live) {
				// Shown somewhere: drop the links on its instances there.
				const instances = new Set(live.nodes.filter((n) => n.data.group === this.groupId).map((n) => n.id));
				live.edges = live.edges.filter((e) =>
					side === 'inputs'
						? !(instances.has(e.target) && e.targetHandle === inHandle(id))
						: !(instances.has(e.source) && e.sourceHandle === outHandle(id))
				);
				groups[gid] = g;
				continue;
			}
			const instances = new Set(g.nodes.filter((n) => n.group === this.groupId).map((n) => n.id));
			groups[gid] = instances.size
				? {
						...g,
						links: g.links.filter((l) =>
							side === 'inputs'
								? !(instances.has(l.to[0]) && l.to[1] === id)
								: !(instances.has(l.from[0]) && l.from[1] === id)
						)
					}
				: g;
		}
		this.groups = groups;
		this.tidyPanels();
	}

	/** A copy of a socket just after it, with a new id and no links, as Blender's Duplicate. */
	duplicateInterfaceSocket(side: Side, id: string, panel?: string): InterfaceSocket | null {
		const list = this.iface[side];
		const i = list.findIndex((s) => s.id === id);
		if (this.readonly || i < 0 || this.isFixed(side, id)) return null;
		const copy: InterfaceSocket = { ...JSON.parse(JSON.stringify(list[i])), id: uid(side === 'inputs' ? 'si' : 'so') };
		if (panel !== undefined) copy.panel = panel;
		this.iface[side] = [...list.slice(0, i + 1), copy, ...list.slice(i + 1)];
		return copy;
	}

	// ── Panels (docs/graph/groups.md#panels) ─────────────────────────────────

	addInterfacePanel(name?: string): PanelDescriptor {
		const panel: PanelDescriptor = { id: uid('pa'), name: name ?? newName('Panel') };
		this.iface.panels = [...(this.iface.panels ?? []), panel];
		return panel;
	}

	/** + in the sidebar's tree: a new panel after the selected one, or the selected socket's, or
	    last; selected. */
	addInterfacePanelAt(): PanelDescriptor | null {
		if (this.readonly) return null;
		const active = this.interfaceActive;
		const panels = this.iface.panels ?? [];
		const after = active?.kind === 'panel' ? active.id : active ? this.iface[active.side].find((s) => s.id === active.id)?.panel : undefined;
		const at = panels.findIndex((p) => p.id === after);
		const panel = this.addInterfacePanel();
		if (at >= 0) this.placeInterfacePanel(panel.id, at + 1);
		this.interfaceActive = { kind: 'panel', id: panel.id };
		return panel;
	}

	updateInterfacePanel(id: string, patch: Partial<Omit<PanelDescriptor, 'id'>>): void {
		this.iface.panels = (this.iface.panels ?? []).map((p) => (p.id === id ? { ...p, ...patch } : p));
		this.tidyPanels();
	}

	/** Move a panel to a place among the panels; its sockets go with it, and the sides' lists
	    follow the panels' order. */
	placeInterfacePanel(id: string, index: number): void {
		if (this.readonly) return;
		this.iface.panels = placePanel(this.iface.panels ?? [], id, index);
		this.reorderSides();
	}

	/** The sides' lists in the tree's order (`orderedSide`). */
	private reorderSides(): void {
		for (const side of ['inputs', 'outputs'] as const) this.iface[side] = orderedSide(this.iface, side, (s) => this.isFixed(side, s));
	}

	/** A copy of a panel just after it, with copies of its sockets (its toggle the copy's), as
	    Blender's Duplicate. */
	duplicateInterfacePanel(id: string): PanelDescriptor | null {
		const panels = this.iface.panels ?? [];
		const i = panels.findIndex((p) => p.id === id);
		if (this.readonly || i < 0) return null;
		const copy: PanelDescriptor = { ...panels[i], id: uid('pa') };
		this.iface.panels = [...panels.slice(0, i + 1), copy, ...panels.slice(i + 1)];
		for (const side of ['outputs', 'inputs'] as const) {
			for (const sock of this.iface[side].filter((s) => s.panel === id)) {
				const dup = this.duplicateInterfaceSocket(side, sock.id, copy.id);
				if (dup && copy.toggle === sock.id) copy.toggle = dup.id;
			}
		}
		if (copy.toggle && copy.toggle === panels[i].toggle) delete copy.toggle;
		this.iface.panels = this.iface.panels.map((p) => (p.id === copy.id ? copy : p));
		// The copies go at the end of their panel's list, in the tree's order.
		this.placeInterfacePanel(copy.id, i + 1);
		return copy;
	}

	/** Remove a panel, keeping its sockets outside any, as Blender does. */
	removeInterfacePanel(id: string): void {
		const rest = (this.iface.panels ?? []).filter((p) => p.id !== id);
		this.iface.panels = rest.length ? rest : undefined;
		for (const side of ['inputs', 'outputs'] as const) {
			const moved = this.iface[side].filter((s) => s.panel === id);
			for (const sock of moved) delete sock.panel;
			// Outside any panel, they're last of those there, in their order.
			if (moved.length) this.iface[side] = [...this.iface[side].filter((s) => !moved.includes(s)), ...moved];
		}
		this.reorderSides();
	}

	// ── The sidebar's tree ───────────────────────────────────────────────────

	/** Duplicate an item of the tree, selecting the copy. */
	duplicateInterfaceItem(item: IfaceItem): void {
		const copy = item.kind === 'panel' ? this.duplicateInterfacePanel(item.id) : this.duplicateInterfaceSocket(item.side, item.id);
		if (copy) this.interfaceActive = item.kind === 'panel' ? { kind: 'panel', id: copy.id } : { kind: 'socket', side: item.side, id: copy.id };
	}

	/** Remove an item of the tree, selecting what `then` says. */
	removeInterfaceItem(item: IfaceItem, then: IfaceItem | null): void {
		if (this.readonly) return;
		if (item.kind === 'panel') this.removeInterfacePanel(item.id);
		else if (this.isFixed(item.side, item.id)) return;
		else this.removeInterfaceSocket(item.side, item.id);
		this.interfaceActive = then;
	}

	/** Each panel's toggle kept a Boolean input in it, as Blender's panel toggle is. */
	private tidyPanels(): void {
		const panels = this.iface.panels;
		if (!panels?.some((p) => p.toggle)) return;
		const fits = (p: PanelDescriptor) => this.iface.inputs.some((s) => s.id === p.toggle && s.panel === p.id && s.type === 'bool');
		if (panels.every((p) => !p.toggle || fits(p))) return;
		this.iface.panels = panels.map((p) => (!p.toggle || fits(p) ? p : { id: p.id, name: p.name, ...(p.description ? { description: p.description } : {}) }));
	}
}

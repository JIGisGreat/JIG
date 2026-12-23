/* A group's interface as one tree, as the sidebar's Group tab lists it (docs/graph/groups.md#the-interface):
   the sockets outside any panel, outputs above inputs, then each panel with its own outputs and
   inputs, the order its nodes draw them in (./panels.ts). Where a dragged item lands, and the
   interface's lists kept in that order. Pure, for the sidebar and the unit tests alike. */

import type { GroupInterface, InterfaceSocket, PanelDescriptor } from './types.ts';

export type Side = 'inputs' | 'outputs';

/** One of the interface's items: a socket, by its side and id, or a panel. */
export type IfaceItem = { kind: 'socket'; side: Side; id: string } | { kind: 'panel'; id: string };

export interface IfaceRow {
	/** Unique in the tree: `outputs:<id>`, `inputs:<id>` or `panel:<id>`. */
	key: string;
	item: IfaceItem;
	/** 0 outside any panel, 1 inside one. */
	depth: number;
	sock?: InterfaceSocket;
	panel?: PanelDescriptor;
	/** The panel it's in, for a socket. */
	in?: string;
}

/** Where a dropped item goes: before or after a row, inside a panel's, or after every row (null). */
export type DropZone = 'before' | 'inside' | 'after';

/** Where an item is put: a socket into a panel (or none) at a place among that panel's sockets of
    its side; a panel at a place among the panels. */
export type Placement = { kind: 'socket'; panel: string | undefined; index: number } | { kind: 'panel'; index: number };

export const itemKey = (item: IfaceItem): string => (item.kind === 'panel' ? `panel:${item.id}` : `${item.side}:${item.id}`);

/** The panel a socket is drawn in: one the interface has, else none. */
function panelOf(iface: GroupInterface, sock: InterfaceSocket): string | undefined {
	return sock.panel && iface.panels?.some((p) => p.id === sock.panel) ? sock.panel : undefined;
}

/** A side's sockets in one panel (undefined: outside any), in order. */
function group(iface: GroupInterface, side: Side, panel: string | undefined): InterfaceSocket[] {
	return iface[side].filter((s) => panelOf(iface, s) === panel);
}

/** The tree's rows: those outside any panel, then each panel's, its sockets left out while it's folded. */
export function interfaceRows(iface: GroupInterface, folded: ReadonlySet<string> = new Set()): IfaceRow[] {
	const rows: IfaceRow[] = [];
	const socks = (panel: string | undefined, depth: number) => {
		for (const side of ['outputs', 'inputs'] as const) {
			for (const sock of group(iface, side, panel)) rows.push({ key: `${side}:${sock.id}`, item: { kind: 'socket', side, id: sock.id }, depth, sock, in: panel });
		}
	};
	socks(undefined, 0);
	for (const panel of iface.panels ?? []) {
		rows.push({ key: `panel:${panel.id}`, item: { kind: 'panel', id: panel.id }, depth: 0, panel });
		if (!folded.has(panel.id)) socks(panel.id, 1);
	}
	return rows;
}

/** A side's sockets in the tree's order: the fixed ones first, then those outside any panel, then
    each panel's. Nodes draw the same whatever the order across panels, but lists of a workflow's
    inputs elsewhere follow it. */
export function orderedSide(iface: GroupInterface, side: Side, fixed: (id: string) => boolean = () => false): InterfaceSocket[] {
	const all = iface[side];
	const out = all.filter((s) => fixed(s.id));
	for (const panel of [undefined, ...(iface.panels ?? []).map((p) => p.id)]) out.push(...group(iface, side, panel).filter((s) => !fixed(s.id)));
	return out;
}

/** Where a dragged item lands when dropped on a row (null: below every row). Outputs stay above
    inputs: an output dropped among inputs goes last of its outputs, an input among outputs first
    of its inputs. A socket dropped before a panel goes last in what's above it, and inside or just
    after one, into it. A panel dropped on a socket goes after that socket's panel, or first. */
export function dropPlacement(iface: GroupInterface, dragged: IfaceItem, target: IfaceRow | null, zone: DropZone): Placement | null {
	const panels = (iface.panels ?? []).filter((p) => !(dragged.kind === 'panel' && p.id === dragged.id));
	if (dragged.kind === 'panel') {
		if (!target) return { kind: 'panel', index: panels.length };
		if (target.item.kind === 'panel') {
			if (target.item.id === dragged.id) return null;
			const at = panels.findIndex((p) => p.id === target.item.id);
			return { kind: 'panel', index: zone === 'before' ? at : at + 1 };
		}
		const at = target.in ? panels.findIndex((p) => p.id === target.in) + 1 : 0;
		return { kind: 'panel', index: at };
	}
	const side = dragged.side;
	const others = (panel: string | undefined) => group(iface, side, panel).filter((s) => s.id !== dragged.id);
	if (!target) {
		const last = iface.panels?.at(-1)?.id;
		return { kind: 'socket', panel: last, index: others(last).length };
	}
	if (target.item.kind === 'panel') {
		const all = iface.panels ?? [];
		const i = all.findIndex((p) => p.id === target.item.id);
		if (zone === 'before') {
			const above = i > 0 ? all[i - 1].id : undefined;
			return { kind: 'socket', panel: above, index: others(above).length };
		}
		const into = target.item.id;
		return { kind: 'socket', panel: into, index: zone === 'after' ? 0 : others(into).length };
	}
	const panel = target.in;
	const list = others(panel);
	if (target.item.side !== side) return { kind: 'socket', panel, index: side === 'outputs' ? list.length : 0 };
	if (target.item.id === dragged.id) return null;
	const at = list.findIndex((s) => s.id === target.item.id);
	return { kind: 'socket', panel, index: zone === 'before' ? at : at + 1 };
}

/** The interface's side with a socket put where a placement says, its lists in the tree's order;
    the socket's `panel` is set on it (the same object), so links and instances, which name it by
    id, keep it. */
export function placeSocket(iface: GroupInterface, side: Side, id: string, at: { panel: string | undefined; index: number }, fixed: (id: string) => boolean = () => false): InterfaceSocket[] {
	const sock = iface[side].find((s) => s.id === id);
	if (!sock || fixed(id)) return iface[side];
	const rest: GroupInterface = { ...iface, [side]: iface[side].filter((s) => s.id !== id) };
	const groups = [undefined, ...(iface.panels ?? []).map((p) => p.id)].map((panel) => ({ panel, list: group(rest, side, panel) }));
	const into = groups.find((g) => g.panel === at.panel) ?? groups[0];
	into.list.splice(Math.max(0, Math.min(at.index, into.list.length)), 0, sock);
	if (into.panel) sock.panel = into.panel;
	else delete sock.panel;
	const all = groups.flatMap((g) => g.list);
	return [...all.filter((s) => fixed(s.id)), ...all.filter((s) => !fixed(s.id))];
}

/** The panels with one moved to a place among the others. */
export function placePanel(panels: PanelDescriptor[], id: string, index: number): PanelDescriptor[] {
	const panel = panels.find((p) => p.id === id);
	if (!panel) return panels;
	const rest = panels.filter((p) => p.id !== id);
	rest.splice(Math.max(0, Math.min(index, rest.length)), 0, panel);
	return rest;
}

/** Where a new socket of a side goes, given what's selected: into the selected panel, last of its
    side, or just after the selected socket of the same side, in its panel, or last of its side
    there; with nothing selected, last outside any panel. */
export function newSocketPlace(iface: GroupInterface, side: Side, selected: IfaceItem | null): { panel: string | undefined; index: number } {
	if (selected?.kind === 'panel' && iface.panels?.some((p) => p.id === selected.id)) return { panel: selected.id, index: group(iface, side, selected.id).length };
	if (selected?.kind === 'socket') {
		const sock = iface[selected.side].find((s) => s.id === selected.id);
		if (sock) {
			const panel = panelOf(iface, sock);
			const list = group(iface, side, panel);
			const at = selected.side === side ? list.findIndex((s) => s.id === sock.id) + 1 : list.length;
			return { panel, index: at };
		}
	}
	return { panel: undefined, index: group(iface, side, undefined).length };
}

/** The row to select once one goes: the next, else the one before, else none. */
export function neighbour(rows: IfaceRow[], key: string): IfaceItem | null {
	const i = rows.findIndex((r) => r.key === key);
	if (i < 0) return null;
	return (rows[i + 1] ?? rows[i - 1])?.item ?? null;
}

/** The selected row: the one chosen, while it's there, else the first. */
export function activeRow(rows: IfaceRow[], chosen: IfaceItem | null): IfaceRow | null {
	const key = chosen && itemKey(chosen);
	return rows.find((r) => r.key === key) ?? rows[0] ?? null;
}

/* A node's panels, Blender's folds of its sockets (docs/graph/nodes/menus-and-panels.md#panels):
   which it has, its type's or its group's interface's (docs/graph/groups.md#panels), and its
   sockets laid out in Blender's order, the sockets outside any panel first, then each panel with
   its toggle, its outputs and its inputs, then the empty sockets that add one. Pure, for the node,
   the sidebar and the unit tests alike. */

import type { GraphNodeData, GroupInterface, NodeDescriptor, PanelDescriptor, ResolvedSocket } from './types.ts';

/** A panel's part of a node: its toggle, drawn in its header, and the rest of its sockets. */
export interface PanelRows {
	panel: PanelDescriptor;
	toggle?: ResolvedSocket;
	outputs: ResolvedSocket[];
	inputs: ResolvedSocket[];
}

export interface Laid {
	/** Outside any panel, before them. */
	outputs: ResolvedSocket[];
	inputs: ResolvedSocket[];
	/** The panels with something in them, in order. */
	panels: PanelRows[];
	/** The empty sockets that add a socket or an item, after the panels, as Blender draws them. */
	after_outputs: ResolvedSocket[];
	after_inputs: ResolvedSocket[];
}

const NONE: PanelDescriptor[] = [];

/** A node's panels: its type's, or for a group instance its group's interface's, and for a Group
    Input or Group Output the interface of the group it's in. */
export function nodePanels(
	def: NodeDescriptor | undefined,
	data: GraphNodeData,
	iface: GroupInterface,
	groupIface: (id: string) => GroupInterface | undefined
): PanelDescriptor[] {
	if (!def) return NONE;
	if (def.kind === 'group') return (data.group ? groupIface(data.group)?.panels : undefined) ?? NONE;
	if (def.kind === 'group_input' || def.kind === 'group_output') return iface.panels ?? NONE;
	return def.panels ?? NONE;
}

/** Whether a node's panels are named by the user, a group's interface's, so drawn as typed and
    never through the node catalogue, as its interface sockets are; a type's are the engine's,
    drawn translated. */
export function userPanels(def: NodeDescriptor | undefined): boolean {
	return def?.kind === 'group' || def?.kind === 'group_input' || def?.kind === 'group_output';
}

/** The sockets with each handle once, the first kept: rows are keyed by it, and a group saved
    with a socket id twice (by hand, or by an older JIG) would otherwise fail drawing every
    instance of it. The list itself when there's nothing twice, as nearly always. */
function oncePer(list: ResolvedSocket[]): ResolvedSocket[] {
	const seen = new Set(list.map((s) => s.handle));
	if (seen.size === list.length) return list;
	seen.clear();
	return list.filter((s) => !seen.has(s.handle) && !!seen.add(s.handle));
}

/** The sockets shown laid out in panels. A socket naming a panel the node doesn't have is drawn
    outside them, and a panel with nothing shown in it isn't drawn, unless it's in `kept` (one
    holding an item list, drawn for its Add row). An item list's empty socket is drawn last in
    its list's panel. */
export function laidOut(panels: PanelDescriptor[], inputs: ResolvedSocket[], outputs: ResolvedSocket[], kept?: Set<string>): Laid {
	inputs = oncePer(inputs);
	outputs = oncePer(outputs);
	const after_outputs = outputs.filter((s) => s.virtual);
	if (!panels.length) {
		const after_inputs = inputs.filter((s) => s.virtual);
		return { outputs: outputs.filter((s) => !s.virtual), inputs: inputs.filter((s) => !s.virtual), panels: [], after_outputs, after_inputs };
	}
	const known = new Set(panels.map((p) => p.id));
	const inside = (s: ResolvedSocket) => !!s.panel && known.has(s.panel);
	const outside = (s: ResolvedSocket) => !s.virtual && !inside(s);
	const after_inputs = inputs.filter((s) => s.virtual && !inside(s));
	const rows: PanelRows[] = [];
	for (const panel of panels) {
		const own_in = inputs.filter((s) => s.panel === panel.id);
		const toggle = panel.toggle ? own_in.find((s) => s.id === panel.toggle) : undefined;
		const row: PanelRows = {
			panel,
			toggle,
			outputs: outputs.filter((s) => !s.virtual && s.panel === panel.id),
			inputs: toggle ? own_in.filter((s) => s !== toggle) : own_in
		};
		if (row.toggle || row.outputs.length || row.inputs.length || kept?.has(panel.id)) rows.push(row);
	}
	return { outputs: outputs.filter(outside), inputs: inputs.filter(outside), panels: rows, after_outputs, after_inputs };
}

/** The panels a node type's input lists are drawn in: each drawn for its list's Add row even when
    nothing else in it is shown. */
export function listPanels(def: NodeDescriptor | undefined): Set<string> {
	return new Set((def?.items ?? []).flatMap((l) => (l.panel && !l.output ? [l.panel] : [])));
}

/** Whether a node's panel is open: as the area has it in a group that can't be changed, else as
    saved with the node, folded until opened, as Blender's start. */
export function panelOpen(data: GraphNodeData, panel: string, here?: Record<string, boolean>): boolean {
	return here?.[panel] ?? data.ui.panels?.[panel] ?? false;
}

/** A node's `ui.panels` with one opened or folded: only open ones kept, none left out. */
export function withPanel(open: Record<string, boolean> | undefined, panel: string, to: boolean): Record<string, boolean> | undefined {
	const next = { ...open };
	if (to) next[panel] = true;
	else delete next[panel];
	return Object.keys(next).length ? next : undefined;
}

/** Whether a panel's contents are greyed, as Blender's are while its toggle is off: an unlinked
    toggle that's false or 0. A linked one's value isn't known, so it isn't. A view effect only:
    the sockets stay linkable and the widgets editable. */
export function panelOff(row: PanelRows, value: (s: ResolvedSocket) => unknown, linked: (s: ResolvedSocket) => boolean): boolean {
	if (!row.toggle || linked(row.toggle)) return false;
	const v = value(row.toggle);
	return v === false || v === 0;
}

/* What each placement offers wires, named, for the Widget tab's wiring
   (docs/editors/dashboard/wiring.md#wires), as the engine's `dashboard_wires.py` has it: a form's
   Group Input and Output sockets, Run and Finished; a widget's parameters, its interface's outputs
   and events, and Refresh; an area widget's editor descriptor (`editor-sockets.ts`; a nested
   dashboard's, its parameters). */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { EDITOR_SOCKETS, editorInputs } from '#lib/app/editor-sockets.ts';
import { EDITORS } from '#lib/app/editors.ts';
import type { Binding } from '#lib/graph/bindings.ts';
import { canConvert, nodeDef, socketType } from '#lib/graph/registry.svelte.ts';
import { menuValue } from '#lib/graph/sockets.ts';
import type { InputDescriptor } from '#lib/graph/types.ts';
import { findLayout } from '#lib/editors/layout/layouts.svelte.ts';
import { shownEditor } from './area-widgets.svelte.ts';
import type { Placement } from './dashboards.svelte.ts';
import { isArea, isWidget, placementTitle } from './grid-placing.ts';
import type { LogicNode } from './wiring-logic.ts';
// A nested dashboard's inputs, its parameters, come from its module.
import './params.svelte.ts';

export interface Socket {
	id: string;
	name: string;
	/** A socket type id; events and actions have none. */
	type: string;
	description?: string;
	default?: unknown;
}

export interface PlacementSockets {
	inputs: Socket[];
	outputs: Socket[];
	events: Socket[];
	actions: Socket[];
}

const NONE: PlacementSockets = { inputs: [], outputs: [], events: [], actions: [] };

/** What a placement on dashboard `d` offers wires. */
export function socketsOf(d: string, p: Placement): PlacementSockets {
	if (isArea(p)) {
		const e = shownEditor(d, p);
		if (!e) return NONE;
		const s = EDITOR_SOCKETS[e.type];
		const inputs = editorInputs(e.type, e.spaces[e.type]);
		if (!s && !inputs.length) return NONE;
		const names = EDITORS[e.type]?.sockets?.() ?? {};
		const named = (x: { id: string; type?: string; name?: string; description?: string; default?: unknown }) =>
			({ id: x.id, name: x.name ?? names[x.id] ?? x.id, type: x.type ?? '', description: x.description, default: x.default });
		return { inputs: inputs.map(named), outputs: (s?.outputs ?? []).map(named), events: [], actions: (s?.actions ?? []).map(named) };
	}
	if (isWidget(p)) {
		const w = findLayout(p.source);
		if (!w) return NONE;
		return {
			inputs: w.parameters.map((x) => ({ id: x.id, name: x.name, type: x.type, description: x.description, default: x.default })),
			outputs: (w.outputs ?? []).map((x) => ({ id: x.id, name: x.name, type: x.type, description: x.description })),
			events: (w.events ?? []).map((x) => ({ id: x.id, name: x.name, type: '', description: x.description })),
			actions: [{ id: 'refresh', name: t('Refresh'), type: '' }]
		};
	}
	return {
		inputs: p.target?.inputs ?? [],
		outputs: p.target?.outputs ?? [],
		events: [{ id: 'finished', name: t('Finished'), type: '' }],
		actions: [{ id: 'run', name: t('Run'), type: '' }]
	};
}

/** What a logic node offers wires: its node's inputs and outputs, from the engine's descriptor,
    typed for its properties (Switch's Type). An input its menu's value doesn't use is left out,
    as a node hides it, unless it's wired (Compare's A and B of the Data Type not picked). */
export function logicSockets(n: LogicNode): PlacementSockets {
	const def = nodeDef(n.type);
	if (!def) return NONE;
	const typeOf = (x: { type: string | null; type_from?: string }) =>
		x.type_from ? (n.properties?.[x.type_from] ?? def.properties.find((p) => p.id === x.type_from)?.default ?? 'any') : (x.type ?? 'any');
	const used = (i: InputDescriptor) =>
		!i.usage_by_menu || !!n.bindings?.[i.id] || i.usage_by_menu.values.includes(menuValue(def, i.usage_by_menu.menu, n.properties, n.values));
	return {
		inputs: def.inputs.filter(used).map((i) => ({ id: i.id, name: t.node(i.name, undefined, i.context), type: typeOf(i), description: tip.node(i.description), default: i.default ?? i.options?.[0]?.value ?? socketType(typeOf(i)).default })),
		outputs: def.outputs.map((o) => ({ id: o.id, name: t.node(o.name, undefined, o.context), type: typeOf(o), description: tip.node(o.description) })),
		events: [],
		actions: []
	};
}

/** A logic node's name: its node's. */
export const logicTitle = (n: LogicNode): string => t.node(nodeDef(n.type)?.label, undefined, nodeDef(n.type)?.label_context) ?? n.type;

/** An option of where a value comes from: another placement's output, as `<placement>/<output>`. */
export interface OutputChoice {
	value: string;
	label: string;
	placement: string;
	output: string;
}

/** Every placement's and logic node's outputs that convert to `type`, but `except`'s (an input
    can't read its own placement, which would loop). */
export function outputChoices(d: string, placements: Placement[], type: string, except?: string, logic: LogicNode[] = []): OutputChoice[] {
	const from = [
		...placements.map((q) => ({ id: q.id, title: placementTitle(q), s: socketsOf(d, q) })),
		...logic.map((n) => ({ id: n.id, title: logicTitle(n), s: logicSockets(n) }))
	];
	return from
		.filter((q) => q.id !== except)
		.flatMap((q) =>
			q.s.outputs.filter((o) => canConvert(o.type, type)).map((o) => ({ value: `${q.id}/${o.id}`, label: `${q.title} › ${o.name}`, placement: q.id, output: o.id }))
		);
}

/** A `placement` binding's value in `outputChoices`. */
export const choiceOf = (b: Binding | undefined): string => (b?.kind === 'placement' ? `${b.placement}/${b.output}` : '');

/** One wire seen from the placement at its other end, for the Widget tab's list of what's wired
    to the selected placement from elsewhere. */
export interface WiredHere {
	/** The other placement. */
	placement: string;
	label: string;
}

/** The wires other placements keep that name `p`: an input bound to one of its outputs, an
    event of theirs that acts on it or sends one of its outputs. */
export function wiredHere(d: string, placements: Placement[], p: Placement, logic: LogicNode[] = []): WiredHere[] {
	const mine = socketsOf(d, p);
	const name = (list: Socket[], id: string | undefined) => list.find((s) => s.id === id)?.name ?? id ?? '';
	const out: WiredHere[] = [];
	for (const n of logic) {
		for (const [i, b] of Object.entries(n.bindings ?? {})) {
			if (b.kind !== 'placement' || b.placement !== p.id) continue;
			const input = name(logicSockets(n).inputs, i);
			out.push({ placement: n.id, label: t('{output} goes to {placement} › {input}', { output: name(mine.outputs, b.output), placement: logicTitle(n), input }) });
		}
	}
	for (const q of placements) {
		if (q.id === p.id) continue;
		const theirs = socketsOf(d, q);
		const them = placementTitle(q);
		for (const [i, b] of Object.entries(q.bindings ?? {})) {
			if (b.kind === 'placement' && b.placement === p.id) {
				out.push({ placement: q.id, label: t('{output} goes to {placement} › {input}', { output: name(mine.outputs, b.output), placement: them, input: name(theirs.inputs, i) }) });
			}
		}
		for (const a of q.actions ?? []) {
			const event = name(theirs.events, a.event);
			if (a.placement === p.id) {
				const what = a.do !== undefined ? name(mine.actions, a.do) : t('Set {input}', { input: name(mine.inputs, a.input) });
				out.push({ placement: q.id, label: t('{placement} › {event}: {action}', { placement: them, event, action: what }) });
			} else if (a.value?.kind === 'placement' && a.value.placement === p.id) {
				out.push({ placement: q.id, label: t('{output} is sent by {placement} › {event}', { output: name(mine.outputs, a.value.output), placement: them, event }) });
			}
		}
	}
	return out;
}

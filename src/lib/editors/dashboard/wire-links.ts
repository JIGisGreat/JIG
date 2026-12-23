/* The Wiring view's links (docs/editors/dashboard/wiring.md#the-wiring-view): a dashboard's wires
   as links between its placements' sockets, a link drawn as a wire added and links cut as wires
   removed, over the placements as `wires.ts` keeps them. A socket's handle is its kind and id:
   `out:` an output and `ev:` an event, on the right; `in:` an input and `do:` an action, on the
   left. The dashboard's parameters are a node of their own (`PARAMS`), as a group's Group Input,
   each an output an input can be bound to. Its logic nodes (`wiring-logic.ts`) are nodes too,
   their inputs bound as a placement's are, by values only. */

import type { Placement } from './dashboards.svelte.ts';
import type { LogicNode } from './wiring-logic.ts';
import type { WireAction } from './wires.ts';

/** What wires join: the placements and the logic nodes, each list whole, as Update Dashboard
    takes them. */
export interface Wired {
	placements: Placement[];
	logic: LogicNode[];
}

export interface WireLink {
	id: string;
	source: string;
	sourceHandle: string;
	target: string;
	targetHandle: string;
	/** A value carried, or an event's. */
	kind: 'value' | 'event';
}

/** One end of a link: a placement and a socket's handle. */
export interface End {
	placement: string;
	handle: string;
}

/** The node of the dashboard's parameters: not a placement id, which can't hold `~`. */
export const PARAMS = '~params';

const handle = (kind: 'out' | 'ev' | 'in' | 'do', id: string) => `${kind}:${id}`;

/** A handle's kind and socket id. */
export function socketOfHandle(h: string | null | undefined): { kind: string; id: string } {
	const at = (h ?? '').indexOf(':');
	return at < 0 ? { kind: '', id: '' } : { kind: h!.slice(0, at), id: h!.slice(at + 1) };
}

const bindingLink = (p: string, input: string) => `b\n${p}\n${input}`;
const actionLink = (p: string, n: number) => `a\n${p}\n${n}`;

/** Every wire as a link: an input bound to an output or to one of the dashboard's `params`, and
    what an event does (run something, or send a value to an input, drawn to that input). */
export function wireLinks(placements: Placement[], params: string[] = [], logic: LogicNode[] = []): WireLink[] {
	const placed = new Set(placements.map((p) => p.id));
	const ids = new Set([...placed, ...logic.map((n) => n.id)]);
	const given = new Set(params);
	const out: WireLink[] = [];
	for (const p of [...placements, ...logic]) {
		for (const [input, b] of Object.entries(p.bindings ?? {})) {
			if (b.kind === 'param' && b.param && given.has(b.param)) {
				out.push({ id: bindingLink(p.id, input), source: PARAMS, sourceHandle: handle('out', b.param), target: p.id, targetHandle: handle('in', input), kind: 'value' });
			}
			if (b.kind !== 'placement' || !b.placement || !b.output || !ids.has(b.placement)) continue;
			out.push({ id: bindingLink(p.id, input), source: b.placement, sourceHandle: handle('out', b.output), target: p.id, targetHandle: handle('in', input), kind: 'value' });
		}
		if (!placed.has(p.id)) continue;
		((p as Placement).actions ?? []).forEach((a, n) => {
			if (!ids.has(a.placement)) return;
			const to = a.do !== undefined ? handle('do', a.do) : handle('in', a.input ?? '');
			out.push({ id: actionLink(p.id, n), source: p.id, sourceHandle: handle('ev', a.event), target: a.placement, targetHandle: to, kind: 'event' });
		});
	}
	return out;
}

/** The wires with a link drawn from `from` to `to` as a wire: an output into an input binds it
    (in place of what it had), to a parameter when it's drawn from `PARAMS`; an event into a
    placement's action or input adds what the event does (an input is sent `value`). Null when it
    makes no wire, or one already there. */
export function connect(w: Wired, from: End, to: End, value?: unknown): Wired | null {
	const f = socketOfHandle(from.handle);
	const t = socketOfHandle(to.handle);
	if (f.kind === 'out' && t.kind === 'in') {
		if (from.placement === to.placement) return null;
		const b = from.placement === PARAMS ? { kind: 'param' as const, param: f.id } : { kind: 'placement' as const, placement: from.placement, output: f.id };
		const bind = <T extends { id: string; bindings?: Placement['bindings'] }>(p: T): T => (p.id === to.placement ? { ...p, bindings: { ...p.bindings, [t.id]: b } } : p);
		return { placements: w.placements.map(bind), logic: w.logic.map(bind) };
	}
	if (f.kind !== 'ev' || (t.kind !== 'do' && t.kind !== 'in') || !w.placements.some((p) => p.id === to.placement)) return null;
	const action: WireAction =
		t.kind === 'do' ? { event: f.id, placement: to.placement, do: t.id } : { event: f.id, placement: to.placement, input: t.id, value: { kind: 'static', value } };
	const owner = w.placements.find((p) => p.id === from.placement);
	const same = (a: WireAction) => a.event === action.event && a.placement === action.placement && a.do === action.do && a.input === action.input;
	if (!owner || (owner.actions ?? []).some(same)) return null;
	return { ...w, placements: w.placements.map((p) => (p === owner ? { ...p, actions: [...(p.actions ?? []), action] } : p)) };
}

/** The wires without those of the links `cut`. */
export function cut(w: Wired, cut: string[]): Wired {
	const gone = new Set(cut);
	const unbound = <T extends { id: string; bindings?: Placement['bindings'] }>(p: T): T => {
		const inputs = Object.keys(p.bindings ?? {}).filter((i) => gone.has(bindingLink(p.id, i)));
		if (!inputs.length) return p;
		const bindings = { ...p.bindings };
		for (const i of inputs) delete bindings[i];
		return { ...p, bindings };
	};
	const placements = w.placements.map((p) => {
		const actions = (p.actions ?? []).filter((_, n) => !gone.has(actionLink(p.id, n)));
		const q = unbound(p);
		return actions.length === (p.actions ?? []).length ? q : { ...q, actions };
	});
	return { placements, logic: w.logic.map(unbound) };
}

/** Each node's column in the view's first layout: how many links lead to it on the longest path
    in, so what gives is left of what takes. A loop (which the engine refuses) stops where it comes
    back. */
export function columns(placements: { id: string }[], links: WireLink[]): Map<string, number> {
	const into = new Map<string, string[]>();
	for (const l of links) if (l.source !== l.target) into.set(l.target, [...(into.get(l.target) ?? []), l.source]);
	const depth = new Map<string, number>();
	for (const start of placements) {
		// Explicit stack: each frame is a placement and whether its sources are done.
		const stack: [string, boolean][] = [[start.id, false]];
		const on = new Set<string>();
		while (stack.length) {
			const [id, done] = stack.pop()!;
			if (done) {
				on.delete(id);
				depth.set(id, Math.max(0, ...(into.get(id) ?? []).map((s) => (depth.get(s) ?? -1) + 1)));
				continue;
			}
			if (depth.has(id) || on.has(id)) continue;
			on.add(id);
			stack.push([id, true]);
			for (const s of into.get(id) ?? []) if (!depth.has(s) && !on.has(s)) stack.push([s, false]);
		}
	}
	return depth;
}

/** The wires without `id` (a placement or a logic node) and every binding that names it. Actions
    that name a placement are its own to drop (Update Dashboard drops them as it goes). */
export function without(w: Wired, id: string): Wired {
	const unbound = <T extends { id: string; bindings?: Placement['bindings'] }>(p: T): T => {
		const named = Object.entries(p.bindings ?? {}).filter(([, b]) => b.kind === 'placement' && b.placement === id);
		if (!named.length) return p;
		const bindings = { ...p.bindings };
		for (const [i] of named) delete bindings[i];
		return { ...p, bindings };
	};
	return { placements: w.placements.filter((p) => p.id !== id).map(unbound), logic: w.logic.filter((n) => n.id !== id).map(unbound) };
}

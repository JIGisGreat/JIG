/* A dashboard's logic nodes (docs/editors/dashboard/wiring.md#logic-in-the-wiring): Compare,
   Boolean Math and Switch, the engine's own nodes placed in the Wiring view, worked out here as the
   wires are carried, so what's shown or sent is decided without a workflow. What each takes and
   gives is its node's descriptor (`placement-sockets.ts`, `logicSockets`); what it does is its
   node's `run`, kept the same by hand and held to the engine's by the cases both read
   (`wiring-logic-cases.json`, `engine/tests/test_dashboard_logic.py`). The engine's twin of the
   list is `dashboard_logic.py`'s `WIRING_NODES`. No runes, so `npm run test:editor` runs it. */

import type { Binding } from '#lib/graph/bindings.ts';

/** One logic node, as the dashboard's `logic` keeps it. */
export interface LogicNode {
	/** Shared with the placements', so a `placement` binding names either. */
	id: string;
	type: string;
	/** Its node's properties: Switch's Type, Compare's Data Type. */
	properties?: Record<string, string>;
	/** Its inputs' own values, where they aren't bound. */
	values?: Record<string, unknown>;
	/** Its inputs bound to a placement's or a logic node's output, or a parameter. */
	bindings?: Record<string, Binding>;
}

type Values = Record<string, unknown>;

const COMPARE: Partial<Record<string, (a: number, b: number) => boolean>> = {
	less: (a, b) => a < b,
	less_equal: (a, b) => a <= b,
	greater: (a, b) => a > b,
	greater_equal: (a, b) => a >= b,
	equal: (a, b) => a === b,
	not_equal: (a, b) => a !== b
};

const BOOLEAN: Partial<Record<string, (a: boolean, b: boolean) => boolean>> = {
	and: (a, b) => a && b,
	or: (a, b) => a || b,
	not: (a) => !a,
	xor: (a, b) => a !== b
};

/** Compare of two texts, its String: Equal or Not Equal, letter for letter, an operation it
    doesn't offer being Equal, as the node's `run`. */
function compareText(v: Values): boolean {
	const same = String(v.a_string ?? '') === String(v.b_string ?? '');
	return v.operation === 'not_equal' ? !same : same;
}

/** Compare of two numbers; nothing, as the node fails, for an operation it hasn't or a value
    that couldn't be made a number (`../layout/coerce.ts` gives it back as it was). */
function compareNumbers(v: Values): Values {
	const op = COMPARE[String(v.operation)];
	return op && typeof v.a === 'number' && typeof v.b === 'number' ? { result: op(v.a, v.b) } : {};
}

/** What each node does with its properties and inputs, converted to their sockets' types as the
    engine converts them, as its `run`. */
const RUNS: Record<string, (v: Values) => Values> = {
	'logic.compare': (v) => (v.data_type === 'string' ? { result: compareText(v) } : compareNumbers(v)),
	'logic.boolean_math': (v) => {
		const op = BOOLEAN[String(v.operation)];
		return op ? { result: op(Boolean(v.a), Boolean(v.b)) } : {};
	},
	'logic.switch': (v) => ({ output: v.switch ? v.true : v.false })
};

/** The node types the wiring offers, in the Add menu's order. */
export const LOGIC_TYPES = Object.keys(RUNS);

/** A logic node's outputs from its inputs, and its properties (Compare's Data Type). */
export function runLogic(type: string, inputs: Values, properties: Record<string, string> = {}): Values {
	return RUNS[type]?.({ ...properties, ...inputs }) ?? {};
}

/** The logic nodes in an order each comes after those it reads, walked with a stack. A loop
    (which the engine refuses) is cut where it comes back. */
export function logicOrder(nodes: LogicNode[]): LogicNode[] {
	const by = new Map(nodes.map((n) => [n.id, n]));
	const reads = (n: LogicNode) =>
		Object.values(n.bindings ?? {}).flatMap((b) => (b.kind === 'placement' && b.placement && by.has(b.placement) ? [b.placement] : []));
	const out: LogicNode[] = [];
	const done = new Set<string>();
	for (const start of nodes) {
		const stack: [string, boolean][] = [[start.id, false]];
		const on = new Set<string>();
		while (stack.length) {
			const [id, after] = stack.pop()!;
			if (after) {
				on.delete(id);
				if (!done.has(id)) {
					done.add(id);
					out.push(by.get(id)!);
				}
				continue;
			}
			if (done.has(id) || on.has(id)) continue;
			on.add(id);
			stack.push([id, true]);
			for (const r of reads(by.get(id)!)) if (!done.has(r) && !on.has(r)) stack.push([r, false]);
		}
	}
	return out;
}

/** Every logic node's outputs, worked out in order: `input` gives one of a node's inputs, of its
    socket's type, given the outputs worked out so far (`upstream`, by node id). */
export function logicValues(nodes: LogicNode[], inputs: (n: LogicNode) => string[], input: (n: LogicNode, socket: string, upstream: Map<string, Values>) => unknown): Map<string, Values> {
	const out = new Map<string, Values>();
	for (const n of logicOrder(nodes)) {
		const v: Values = {};
		for (const s of inputs(n)) v[s] = input(n, s, out);
		out.set(n.id, runLogic(n.type, v, n.properties));
	}
	return out;
}

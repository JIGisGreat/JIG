/* Wires between placements (docs/editors/dashboard/apps.md), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import type { Placement } from './dashboards.svelte.ts';
import { onEvent } from './wires.ts';
import { coerced } from '../layout/coerce.ts';
import { logicOrder, logicValues, runLogic, type LogicNode } from './wiring-logic.ts';
import { columns, connect, cut, PARAMS, wireLinks, type Wired } from './wire-links.ts';

const placed = (id: string, more: Partial<Placement> = {}): Placement => ({
	id, source: 'area', x: 0, y: 0, w: 4, h: 3, title: '', values: {}, inputs: true, update: 'manual', every: 300, ...more
});

const only = (...placements: Placement[]): Wired => ({ placements, logic: [] });

test('an event sends its values before it runs anything, and runs each thing once', () => {
	const { sends, runs } = onEvent(
		[
			{ event: 'press', placement: 'form', do: 'run' },
			{ event: 'loaded', placement: 'other', do: 'run' },
			{ event: 'press', placement: 'form', input: 'x', value: { kind: 'static', value: 3 } },
			{ event: 'press', placement: 'form', do: 'run' },
			{ event: 'press', placement: 'w', do: 'refresh' }
		],
		'press'
	);
	assert.deepEqual(sends.map((a) => a.input), ['x']);
	assert.deepEqual(runs.map((a) => `${a.placement} ${a.do}`), ['form run', 'w refresh']);
});

test('the Wiring view draws each wire as a link, and links drawn and cut are wires', () => {
	const form = placed('form');
	const w = placed('w', {
		bindings: { city: { kind: 'placement', placement: 'form', output: 'text' } },
		actions: [{ event: 'press', placement: 'form', do: 'run' }]
	});
	const links = wireLinks([form, w]);
	assert.deepEqual(links.map((l) => [l.source, l.sourceHandle, l.target, l.targetHandle, l.kind]), [
		['form', 'out:text', 'w', 'in:city', 'value'],
		['w', 'ev:press', 'form', 'do:run', 'event']
	]);
	assert.equal(connect(only(form, w), { placement: 'w', handle: 'ev:press' }, { placement: 'form', handle: 'do:run' }), null, 'already there');
	assert.equal(connect(only(form, w), { placement: 'w', handle: 'out:x' }, { placement: 'w', handle: 'in:city' }), null, 'its own');
	assert.equal(connect(only(form, w), { placement: 'w', handle: 'out:x' }, { placement: 'form', handle: 'do:run' }), null, 'no such wire');
	const sent = connect(only(form, w), { placement: 'w', handle: 'ev:press' }, { placement: 'form', handle: 'in:name' }, 'Ada')!;
	assert.deepEqual(sent.placements[1].actions?.[1], { event: 'press', placement: 'form', input: 'name', value: { kind: 'static', value: 'Ada' } });
	const bound = connect(only(form, w), { placement: 'form', handle: 'out:other' }, { placement: 'w', handle: 'in:city' })!;
	assert.deepEqual(bound.placements[1].bindings, { city: { kind: 'placement', placement: 'form', output: 'other' } });
	const [, left] = cut(only(form, w), links.map((l) => l.id)).placements;
	assert.deepEqual([left.bindings, left.actions], [{}, []]);
	assert.equal(cut(only(form, w), []).placements[1], w, 'untouched placements are kept as they are');
});

test('the first layout puts what gives left of what takes, a loop and all', () => {
	const ps = ['a', 'b', 'c', 'd'].map((id) => placed(id));
	const link = (source: string, target: string) => ({ id: `${source}${target}`, source, sourceHandle: '', target, targetHandle: '', kind: 'value' as const });
	const c = columns(ps, [link('a', 'b'), link('b', 'c'), link('a', 'c'), link('c', 'b')]);
	assert.equal(c.get('a'), 0);
	assert.equal(c.get('d'), 0);
	assert.ok(c.get('c')! >= 1 && c.get('b')! >= 1);
});

test('the dashboard’s parameters are a node of their own, an input drawn from one bound to it', () => {
	const w = placed('w', { bindings: { city: { kind: 'param', param: 'city' }, gone: { kind: 'param', param: 'old' } } });
	const links = wireLinks([w], ['city']);
	assert.deepEqual(links.map((l) => [l.source, l.sourceHandle, l.target, l.targetHandle]), [[PARAMS, 'out:city', 'w', 'in:city']]);
	const next = connect(only(placed('f')), { placement: PARAMS, handle: 'out:city' }, { placement: 'f', handle: 'in:query' });
	assert.deepEqual(next?.placements[0].bindings, { query: { kind: 'param', param: 'city' } });
	assert.deepEqual(cut(only(w), [links[0].id]).placements[0].bindings, { gone: { kind: 'param', param: 'old' } });
});

test('a logic node is wired as a placement is, by values only, and never sent an event', () => {
	const form = placed('form', { actions: [] });
	const cmp: LogicNode = { id: 'cmp', type: 'logic.compare', bindings: { a: { kind: 'placement', placement: 'form', output: 'temp' } } };
	const sw: LogicNode = { id: 'sw', type: 'logic.switch', properties: { data_type: 'string' } };
	const w: Wired = { placements: [form, placed('img')], logic: [cmp, sw] };
	const bound = connect(w, { placement: 'cmp', handle: 'out:result' }, { placement: 'sw', handle: 'in:switch' })!;
	assert.deepEqual(bound.logic[1].bindings, { switch: { kind: 'placement', placement: 'cmp', output: 'result' } });
	const shown = connect(bound, { placement: 'sw', handle: 'out:output' }, { placement: 'img', handle: 'in:image' })!;
	const links = wireLinks(shown.placements, [], shown.logic);
	assert.deepEqual(links.map((l) => `${l.source}>${l.target}`), ['sw>img', 'form>cmp', 'cmp>sw']);
	assert.equal(connect(w, { placement: 'form', handle: 'ev:finished' }, { placement: 'sw', handle: 'in:true' }), null);
	const c = columns([...shown.placements, ...shown.logic], links);
	assert.deepEqual(['form', 'cmp', 'sw', 'img'].map((id) => c.get(id)), [0, 1, 2, 3]);
	const left = cut(shown, links.filter((l) => l.target === 'sw').map((l) => l.id));
	assert.deepEqual(left.logic[1].bindings, {});
	assert.equal(left.logic[0], shown.logic[0]);
});

test('logic nodes are worked out after what they read, and do what their nodes do', () => {
	type Case = { type: string; properties?: Record<string, string>; inputs: Record<string, unknown>; outputs: Record<string, unknown>; raw?: boolean; types?: Record<string, string> };
	const cases = JSON.parse(readFileSync(new URL('./wiring-logic-cases.json', import.meta.url), 'utf8')) as Case[];
	// A raw case's inputs are converted to their sockets' types first, as carrying converts them.
	const given = (c: Case) => (c.raw ? Object.fromEntries(Object.entries(c.inputs).map(([k, v]) => [k, coerced(v, c.types?.[k] ?? '')])) : c.inputs);
	for (const c of cases) assert.deepEqual(runLogic(c.type, given(c), c.properties), c.outputs, JSON.stringify(c));
	const a: LogicNode = { id: 'a', type: 'logic.switch', bindings: { switch: { kind: 'placement', placement: 'b', output: 'result' } }, values: { true: 'on', false: 'off' } };
	const b: LogicNode = { id: 'b', type: 'logic.compare', values: { operation: 'greater', a: 5, b: 2 } };
	assert.deepEqual(logicOrder([a, b]).map((n) => n.id), ['b', 'a']);
	const loop: LogicNode = { ...b, bindings: { a: { kind: 'placement', placement: 'a', output: 'output' } } };
	assert.equal(logicOrder([a, loop]).length, 2, 'a loop is cut, not followed forever');
	const sockets: Record<string, string[]> = { 'logic.switch': ['switch', 'false', 'true'], 'logic.compare': ['operation', 'a', 'b'] };
	const values = logicValues([a, b], (n) => sockets[n.type], (n, s, up) => {
		const bound = n.bindings?.[s];
		return bound?.kind === 'placement' ? up.get(bound.placement!)?.[bound.output!] : n.values?.[s];
	});
	assert.deepEqual(values.get('a'), { output: 'on' });
});

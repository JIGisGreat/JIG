/* A group's interface as the Group tab's tree, and where a dragged item lands
   (docs/graph/groups.md#the-interface), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { activeRow, dropPlacement, interfaceRows, neighbour, newSocketPlace, orderedSide, placePanel, placeSocket } from './interface-tree.ts';
import type { GroupInterface } from './types.ts';

function iface(): GroupInterface {
	return {
		inputs: [
			{ id: 'a', name: 'A', type: 'float' },
			{ id: 'b', name: 'B', type: 'bool', panel: 'p' },
			{ id: 'c', name: 'C', type: 'float' },
			{ id: 'd', name: 'D', type: 'float', panel: 'q' }
		],
		outputs: [
			{ id: 'x', name: 'X', type: 'float', panel: 'p' },
			{ id: 'y', name: 'Y', type: 'float' }
		],
		panels: [
			{ id: 'p', name: 'P', toggle: 'b' },
			{ id: 'q', name: 'Q' }
		]
	};
}

const keys = (i: GroupInterface, folded?: Set<string>) => interfaceRows(i, folded).map((r) => r.key);

test('the tree lists outputs above inputs, outside panels first, then each panel', () => {
	assert.deepEqual(keys(iface()), ['outputs:y', 'inputs:a', 'inputs:c', 'panel:p', 'outputs:x', 'inputs:b', 'panel:q', 'inputs:d']);
	assert.deepEqual(keys(iface(), new Set(['p'])), ['outputs:y', 'inputs:a', 'inputs:c', 'panel:p', 'panel:q', 'inputs:d']);
	const rows = interfaceRows(iface());
	assert.equal(rows.find((r) => r.key === 'inputs:b')?.depth, 1);
	assert.equal(rows.find((r) => r.key === 'inputs:b')?.in, 'p');
});

test('a socket naming a panel the interface lacks is listed outside them', () => {
	const i = iface();
	i.inputs[0].panel = 'gone';
	assert.equal(keys(i)[1], 'inputs:a');
});

test('the lists are kept in the tree’s order, fixed sockets first', () => {
	assert.deepEqual(orderedSide(iface(), 'inputs').map((s) => s.id), ['a', 'c', 'b', 'd']);
	assert.deepEqual(orderedSide(iface(), 'inputs', (id) => id === 'c').map((s) => s.id), ['c', 'a', 'b', 'd']);
});

test('a socket dropped before or after one of its side lands there, in that one’s panel', () => {
	const i = iface();
	const rows = interfaceRows(i);
	const row = (k: string) => rows.find((r) => r.key === k)!;
	assert.deepEqual(dropPlacement(i, { kind: 'socket', side: 'inputs', id: 'c' }, row('inputs:a'), 'before'), { kind: 'socket', panel: undefined, index: 0 });
	assert.deepEqual(dropPlacement(i, { kind: 'socket', side: 'inputs', id: 'a' }, row('inputs:b'), 'after'), { kind: 'socket', panel: 'p', index: 1 });
	// Outputs stay above inputs.
	assert.deepEqual(dropPlacement(i, { kind: 'socket', side: 'outputs', id: 'y' }, row('inputs:b'), 'after'), { kind: 'socket', panel: 'p', index: 1 });
	assert.deepEqual(dropPlacement(i, { kind: 'socket', side: 'inputs', id: 'a' }, row('outputs:x'), 'before'), { kind: 'socket', panel: 'p', index: 0 });
	// Onto itself does nothing.
	assert.equal(dropPlacement(i, { kind: 'socket', side: 'inputs', id: 'a' }, row('inputs:a'), 'after'), null);
});

test('a socket dropped on a panel goes inside it, or before it into what’s above', () => {
	const i = iface();
	const rows = interfaceRows(i);
	const q = rows.find((r) => r.key === 'panel:q')!;
	const p = rows.find((r) => r.key === 'panel:p')!;
	const a = { kind: 'socket', side: 'inputs', id: 'a' } as const;
	assert.deepEqual(dropPlacement(i, a, q, 'inside'), { kind: 'socket', panel: 'q', index: 1 });
	assert.deepEqual(dropPlacement(i, a, q, 'after'), { kind: 'socket', panel: 'q', index: 0 });
	assert.deepEqual(dropPlacement(i, a, q, 'before'), { kind: 'socket', panel: 'p', index: 1 });
	assert.deepEqual(dropPlacement(i, { kind: 'socket', side: 'inputs', id: 'd' }, p, 'before'), { kind: 'socket', panel: undefined, index: 2 });
	assert.deepEqual(dropPlacement(i, a, null, 'after'), { kind: 'socket', panel: 'q', index: 1 });
});

test('a panel dropped among panels moves among them, on a socket after its panel', () => {
	const i = iface();
	const rows = interfaceRows(i);
	const row = (k: string) => rows.find((r) => r.key === k)!;
	const q = { kind: 'panel', id: 'q' } as const;
	assert.deepEqual(dropPlacement(i, q, row('panel:p'), 'before'), { kind: 'panel', index: 0 });
	assert.deepEqual(dropPlacement(i, q, row('inputs:a'), 'after'), { kind: 'panel', index: 0 });
	assert.deepEqual(dropPlacement(i, { kind: 'panel', id: 'p' }, row('inputs:d'), 'after'), { kind: 'panel', index: 1 });
	assert.deepEqual(placePanel(i.panels!, 'q', 0).map((p) => p.id), ['q', 'p']);
});

test('placing a socket sets its panel and keeps the side in the tree’s order', () => {
	const i = iface();
	const a = i.inputs[0];
	i.inputs = placeSocket(i, 'inputs', 'a', { panel: 'q', index: 0 });
	assert.equal(a.panel, 'q');
	assert.deepEqual(i.inputs.map((s) => s.id), ['c', 'b', 'a', 'd']);
	i.inputs = placeSocket(i, 'inputs', 'a', { panel: undefined, index: 1 });
	assert.equal(a.panel, undefined);
	assert.deepEqual(i.inputs.map((s) => s.id), ['c', 'a', 'b', 'd']);
	// A fixed socket stays first; others can't go before it.
	const fixed = (id: string) => id === 'c';
	i.inputs = placeSocket(i, 'inputs', 'b', { panel: undefined, index: 0 }, fixed);
	assert.deepEqual(i.inputs.map((s) => s.id), ['c', 'b', 'a', 'd']);
	assert.deepEqual(placeSocket(i, 'inputs', 'c', { panel: 'q', index: 0 }, fixed).map((s) => s.id), ['c', 'b', 'a', 'd']);
});

test('+ puts a new socket by what’s selected', () => {
	const i = iface();
	assert.deepEqual(newSocketPlace(i, 'inputs', null), { panel: undefined, index: 2 });
	assert.deepEqual(newSocketPlace(i, 'inputs', { kind: 'panel', id: 'p' }), { panel: 'p', index: 1 });
	assert.deepEqual(newSocketPlace(i, 'inputs', { kind: 'socket', side: 'inputs', id: 'a' }), { panel: undefined, index: 1 });
	assert.deepEqual(newSocketPlace(i, 'inputs', { kind: 'socket', side: 'outputs', id: 'x' }), { panel: 'p', index: 1 });
});

test('the selection falls back to the first row, and moves on to a neighbour when one goes', () => {
	const rows = interfaceRows(iface());
	assert.equal(activeRow(rows, null)?.key, 'outputs:y');
	assert.equal(activeRow(rows, { kind: 'panel', id: 'q' })?.key, 'panel:q');
	assert.equal(activeRow(rows, { kind: 'panel', id: 'gone' })?.key, 'outputs:y');
	assert.deepEqual(neighbour(rows, 'inputs:a'), { kind: 'socket', side: 'inputs', id: 'c' });
	assert.deepEqual(neighbour(rows, 'inputs:d'), { kind: 'panel', id: 'q' });
});

/* Several components dropped together (./place-many.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { LayoutComponent } from './layout-types.ts';
import { movers, placeMany } from './place-many.ts';

const holds = (x: LayoutComponent) => ['card', 'row'].includes(x.type);
const c = (id: string, type: string, parent: string | null = null): LayoutComponent => ({ id, type, parent, props: {}, on: {} });
const order = (list: LayoutComponent[]) => list.map((x) => `${x.parent ?? ''}>${x.id}`);

test('the selected go inside a container last, in the tree order whatever the order chosen', () => {
	const list = [c('a', 'text'), c('b', 'text'), c('box', 'card'), c('in', 'text', 'box'), c('d', 'text')];
	const r = placeMany(list, ['d', 'a', 'b'], 'box', null, holds)!;
	assert.deepEqual(order(r.list), ['>box', 'box>in', 'box>a', 'box>b', 'box>d']);
	assert.deepEqual(r.moved.map((x) => x.id), ['a', 'b', 'd']);
});

test('before a target, and after one whose next sibling is moving too', () => {
	const list = [c('a', 'text'), c('b', 'text'), c('t', 'text'), c('d', 'text')];
	assert.deepEqual(placeMany(list, ['a', 'd'], null, 'b', holds)!.list.map((x) => x.id), ['a', 'd', 'b', 't']);
	// After t means before d, which is moving: it goes before the next that stays, so last.
	assert.deepEqual(placeMany(list, ['b', 'd'], null, 'd', holds)!.list.map((x) => x.id), ['a', 't', 'b', 'd']);
});

test('one inside another selected travels with it and keeps its nesting', () => {
	const list = [c('x', 'text'), c('p', 'row'), c('k', 'text', 'p'), c('box', 'card')];
	assert.deepEqual(movers(list, ['k', 'p']).map((m) => m.id), ['p']);
	const r = placeMany(list, ['k', 'p'], 'box', null, holds)!;
	assert.deepEqual(order(r.list).sort(), ['>x', 'box>p', 'p>k', '>box'].sort());
});

test('nothing goes into one moved or inside one moved, and a drop that changes nothing is none', () => {
	const list = [c('p', 'row'), c('k', 'row', 'p'), c('g', 'text', 'k'), c('o', 'text'), c('q', 'card')];
	assert.equal(placeMany(list, ['p', 'o'], 'p', null, holds), null);
	assert.equal(placeMany(list, ['p', 'o'], 'k', null, holds), null);
	assert.equal(placeMany(list, ['p'], 'q', null, holds) === null, false);
	assert.equal(placeMany(list, ['o', 'q'], null, null, holds), null);
});

test('500 components move quickly', () => {
	const list = [c('box', 'card')];
	for (let i = 0; i < 500; i++) list.push(c(`n${i}`, 'text'));
	const ids = list.slice(1).filter((_, i) => i % 2 === 0).map((x) => x.id);
	const t0 = performance.now();
	const r = placeMany(list, ids, 'box', null, holds)!;
	assert.ok(performance.now() - t0 < 500);
	assert.equal(r.moved.length, 250);
	assert.equal(r.list.filter((x) => x.parent === 'box').length, 250);
});

/* A Web Template's slots and which a Page's components fill (./slots.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { LayoutComponent } from './layout-types.ts';
import { bodySlot, slotFills, slotKey, slotsIn } from './slots.ts';

const c = (id: string, type: string, parent: string | null = null, more: Partial<LayoutComponent> = {}): LayoutComponent => ({ id, type, parent, props: {}, on: {}, ...more });
const slot = (id: string, name: string | null, parent: string | null = null) =>
	c(id, 'slot', parent, { props: name === null ? {} : { name: { kind: 'static', value: name } } });

test('a template’s slots are named in the order they’re drawn, each once, Content when unnamed', () => {
	const template = [c('row', 'row'), slot('side', 'Side Bar', 'row'), slot('main', null), c('t', 'text'), slot('again', 'side bar')];
	assert.deepEqual(slotsIn(template), ['Side Bar', 'Content']);
	assert.deepEqual(slotsIn([c('t', 'text')]), []);
});

test('a page’s component fills the slot it names, else Content, else the first', () => {
	const roots = [c('a', 'text', null, { slot: 'Hero' }), c('b', 'text'), c('x', 'text', null, { slot: 'Gone' }), c('s', 'text', null, { slot: ' side  bar' })];
	const fills = slotFills(roots, ['Hero', 'Content', 'Side Bar']);
	assert.deepEqual([...fills.entries()].map(([k, v]) => [k, v.map((x) => x.id)]), [['hero', ['a']], ['content', ['b', 'x']], ['sidebar', ['s']]]);
	// No Content: the first slot takes what names none.
	const first = slotFills(roots, ['Hero', 'Side Bar']);
	assert.deepEqual(first.get('hero')!.map((x) => x.id), ['a', 'b', 'x']);
	// No slots: nothing is filled.
	assert.equal(slotFills(roots, []).size, 0);
});

test('a post’s Body goes into Content, or the first slot', () => {
	assert.equal(bodySlot(['Hero', 'Content']), 'content');
	assert.equal(bodySlot(['Hero']), 'hero');
	assert.equal(bodySlot([]), '');
	assert.equal(slotKey(' Main  Text '), 'maintext');
});

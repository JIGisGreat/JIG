/* Components copied (docs/editors/layout-editor/the-editor.md), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { duplicated, DUPLICATE_OFFSET } from './copies.ts';
import type { LayoutComponent } from './layout-types.ts';

const c = (id: string, type: string, parent: string | null = null, extra: Partial<LayoutComponent> = {}): LayoutComponent => ({ id, type, parent, props: {}, on: {}, ...extra });

const ids = () => {
	let n = 0;
	return () => `n${++n}`;
};

test('a copy follows what it copies in its container, with what is inside it', () => {
	const list = [c('card', 'card'), c('field', 'textfield', 'card'), c('t', 'text', 'card', { props: { text: { kind: 'control', component: 'field' } } }), c('after', 'text')];
	const { list: out, made } = duplicated(list, ['card'], ids());
	assert.deepEqual(out.map((x) => x.id), ['card', 'field', 't', 'n1', 'n2', 'n3', 'after']);
	assert.deepEqual(made, ['n1']);
	assert.deepEqual(out.slice(3, 6).map((x) => x.parent), [null, 'n1', 'n1']);
	// A binding to a control copied with it names the copy; the original is untouched.
	assert.deepEqual(out[5].props.text, { kind: 'control', component: 'n2' });
	assert.deepEqual(out[2].props.text, { kind: 'control', component: 'field' });
});

test('one inside another chosen is copied once, and a copy on a page moves a little', () => {
	const list = [c('a', 'row', null, { box: { x: 10, y: 20, w: 100, h: 50 } }), c('b', 'text', 'a'), c('d', 'text')];
	const { list: out, made } = duplicated(list, ['b', 'a', 'd'], ids());
	assert.deepEqual(made, ['n1', 'n3']);
	assert.equal(out.length, 6);
	assert.deepEqual(out[2].box, { x: 10 + DUPLICATE_OFFSET, y: 20 + DUPLICATE_OFFSET, w: 100, h: 50 });
	assert.deepEqual(out.map((x) => x.id), ['a', 'b', 'n1', 'n2', 'd', 'n3']);
});

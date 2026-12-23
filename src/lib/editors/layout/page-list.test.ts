import { test } from 'node:test';
import assert from 'node:assert/strict';
import { blankPage, copiedPage, movedPage, pageAfterRemoving, withPage } from './page-list.ts';
import type { LayoutPage } from './layout-types.ts';

const page = (id: string): LayoutPage => ({ id, components: [], notes: '', template: null });
const ids = (ps: LayoutPage[]) => ps.map((p) => p.id).join('');

test('a copied page has new ids, its tree and its bindings to its own controls following', () => {
	let n = 0;
	const from: LayoutPage = {
		id: 'p', notes: 'Say hello', template: 'layout:t',
		components: [
			{ id: 'box', type: 'stack', parent: null, props: {}, on: {}, box: { x: 1, y: 2, w: 3, h: 4 } },
			{ id: 'in', type: 'input', parent: 'box', props: {}, on: {} },
			{ id: 'say', type: 'text', parent: 'box', props: { text: { kind: 'control', component: 'in' }, size: { kind: 'control', component: 'elsewhere' } }, on: {} }
		]
	};
	const got = copiedPage(from, () => `n${n++}`);
	assert.equal(got.notes, 'Say hello');
	assert.equal(got.template, 'layout:t');
	assert.notEqual(got.id, 'p');
	const [box, inner, say] = got.components;
	assert.deepEqual([box.id, inner.id, say.id], ['n0', 'n1', 'n2']);
	assert.equal(inner.parent, 'n0');
	assert.deepEqual(box.box, { x: 1, y: 2, w: 3, h: 4 });
	assert.equal(say.props.text.component, 'n1');
	assert.equal(say.props.size.component, 'elsewhere');
	// The original is left as it was.
	assert.equal(from.components[2].props.text.component, 'in');
});

test('pages are added, moved and taken out in order', () => {
	const ps = [page('a'), page('b'), page('c')];
	assert.equal(ids(withPage(ps, page('x'), 'a')), 'axbc');
	assert.equal(ids(withPage(ps, page('x'), null)), 'abcx');
	assert.equal(ids(movedPage(ps, 'c', 'a')), 'cab');
	assert.equal(ids(movedPage(ps, 'a', null)), 'bca');
	assert.equal(ids(movedPage(ps, 'a', 'c')), 'bac');
	assert.equal(movedPage(ps, 'a', 'b'), ps);
	assert.equal(movedPage(ps, 'b', 'b'), ps);
	assert.equal(pageAfterRemoving(ps, 'b'), 'c');
	assert.equal(pageAfterRemoving(ps, 'c'), 'b');
	assert.equal(pageAfterRemoving([page('a')], 'a'), null);
	assert.equal(blankPage('layout:t').template, 'layout:t');
});

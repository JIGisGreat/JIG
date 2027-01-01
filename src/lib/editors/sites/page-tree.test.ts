/* The Pages list as a tree (./page-tree.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { branch, pageTree, parentChoices, reordered } from './page-tree.ts';
import type { SiteRow } from './site-rows.ts';

const row = (key: string, layout = `layout:${key}`, more: Partial<SiteRow> = {}): SiteRow => ({
	key, kind: 'page', title: key, address: `/${key}/`, status: 'published', layout, template: '', date: '', changed: false, behind: false, to: '', type: '', language: '', ...more
});
const shown = (t: ReturnType<typeof pageTree>) => t.rows.map((r) => `${'  '.repeat(t.depth.get(r.key) ?? 0)}${r.key}`);

test('each Page is under its parent, in the order the list is sorted, folded ones hiding theirs', () => {
	const rows = [row('about'), row('home'), row('lead'), row('team'), row('old', '', { kind: 'redirect' })];
	const parents = { 'layout:team': 'layout:about', 'layout:lead': 'layout:team' };
	const t = pageTree(rows, parents, new Set());
	assert.deepEqual(shown(t), ['about', '  team', '    lead', 'home', 'old']);
	assert.deepEqual([...t.kids].sort(), ['about', 'team']);
	const f = pageTree(rows, parents, new Set(['layout:team']));
	assert.deepEqual(shown(f), ['about', '  team', 'home', 'old']);
	assert.ok(f.kids.has('team'));
	assert.deepEqual(branch(t, 'about').sort(), ['lead', 'team']);
});

test('a search shows its matches with every row above them, unfolded', () => {
	const rows = [row('about'), row('home'), row('lead'), row('team')];
	const parents = { 'layout:team': 'layout:about', 'layout:lead': 'layout:team' };
	const t = pageTree(rows, parents, new Set(['layout:about']), new Set(['lead']));
	assert.deepEqual(shown(t), ['about', '  team', '    lead']);
});

test('a parent not listed leaves its child at the top, and a loop loses no row', () => {
	const rows = [row('a'), row('b'), row('c')];
	assert.deepEqual(shown(pageTree(rows, { 'layout:a': 'layout:gone' }, new Set())), ['a', 'b', 'c']);
	const looped = pageTree(rows, { 'layout:a': 'layout:b', 'layout:b': 'layout:a' }, new Set());
	assert.deepEqual(looped.rows.map((r) => r.key).sort(), ['a', 'b', 'c']);
});

test('a chain of a thousand is flattened with a stack', () => {
	const rows = Array.from({ length: 1000 }, (_, i) => row(`p${String(i).padStart(4, '0')}`));
	const parents = Object.fromEntries(rows.slice(1).map((r, i) => [r.layout, rows[i].layout]));
	const t = pageTree(rows, parents, new Set());
	assert.equal(t.rows.length, 1000);
	assert.equal(t.depth.get(rows[999].key), 999);
	assert.equal(pageTree(rows, parents, new Set([rows[0].layout])).rows.length, 1);
	assert.equal(branch(t, rows[0].key).length, 999);
});

test('a Page can be put under any other but those under it', () => {
	const rows = [row('about'), row('team'), row('lead'), row('home')];
	const parents = { 'layout:team': 'layout:about', 'layout:lead': 'layout:team' };
	assert.deepEqual(parentChoices(rows, parents, 'layout:about').map((r) => r.key), ['home']);
	assert.deepEqual(parentChoices(rows, parents, 'layout:lead').map((r) => r.key), ['about', 'home', 'team']);
});

test('a Page dragged among its siblings numbers them all in their new order, only those that change', () => {
	const [a, b, c] = [row('a'), row('b'), row('c')];
	const t = pageTree([a, b, c, row('d')], { 'layout:d': 'layout:a' }, new Set());
	assert.equal(t.parent.get('d'), 'a');
	assert.equal(t.parent.get('b'), '');
	assert.deepEqual(reordered([a, b, c], c, a, false, {}), { 'layout:c': 1, 'layout:a': 2, 'layout:b': 3 });
	assert.deepEqual(reordered([a, b, c], a, c, true, { 'layout:b': 1 }), { 'layout:c': 2, 'layout:a': 3 });
	// Where it is already, or not a sibling: nothing.
	assert.deepEqual(reordered([a, b, c], a, b, false, {}), {});
	assert.deepEqual(reordered([a, b], c, a, false, {}), {});
});

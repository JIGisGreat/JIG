/* A tab's layout change made again over one saved elsewhere since (./rebase.ts), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { rebaseLayout } from './rebase.ts';

const area = (id: string, zoom = 1) => ({ kind: 'area', id, type: 'node', spaces: { node: { zoom } } });
const layout = (workspaces: unknown[], active = 'w1') => ({ version: 1, active, workspaces });

test('each tab’s change is kept when they changed different things', () => {
	const base = layout([{ id: 'w1', name: 'One', root: area('a') }, { id: 'w2', name: 'Two', root: area('b') }]);
	const ours = layout([{ id: 'w1', name: 'One', root: area('a', 2) }, { id: 'w2', name: 'Two', root: area('b') }], 'w2');
	const theirs = layout([{ id: 'w1', name: 'Renamed', root: area('a') }, { id: 'w2', name: 'Two', root: area('b', 3) }]);
	assert.deepEqual(
		rebaseLayout(base, ours, theirs),
		layout([{ id: 'w1', name: 'Renamed', root: area('a', 2) }, { id: 'w2', name: 'Two', root: area('b', 3) }], 'w2')
	);
});

test('a workspace added here and one added there are both kept, each where it was put', () => {
	const one = { id: 'w1', name: 'One' };
	const base = layout([one]);
	const ours = layout([{ id: 'new', name: 'Mine' }, one]);
	const theirs = layout([one, { id: 'other', name: 'Theirs' }]);
	const got = rebaseLayout(base, ours, theirs) as { workspaces: { id: string }[] };
	assert.deepEqual(got.workspaces.map((w) => w.id), ['new', 'w1', 'other']);
});

test('a workspace deleted here goes; one deleted there isn’t brought back by a change to it', () => {
	const base = layout([{ id: 'w1', name: 'One' }, { id: 'w2', name: 'Two' }]);
	const ours = layout([{ id: 'w2', name: 'Two again' }]);
	const theirs = layout([{ id: 'w1', name: 'One' }]);
	assert.deepEqual((rebaseLayout(base, ours, theirs) as { workspaces: unknown[] }).workspaces, []);
});

test('moving a workspace keeps the others’ new ones where they are', () => {
	const base = layout([{ id: 'a' }, { id: 'b' }, { id: 'c' }]);
	const ours = layout([{ id: 'c' }, { id: 'a' }, { id: 'b' }]);
	const theirs = layout([{ id: 'a' }, { id: 'x' }, { id: 'b' }, { id: 'c' }]);
	const got = rebaseLayout(base, ours, theirs) as { workspaces: { id: string }[] };
	assert.deepEqual(got.workspaces.map((w) => w.id), ['c', 'x', 'a', 'b']);
});

test('a change to an area that was split or replaced there is dropped, not written into another', () => {
	const base = layout([{ id: 'w1', root: area('a') }]);
	const ours = layout([{ id: 'w1', root: area('a', 5) }]);
	const split = { kind: 'split', id: 's', dir: 'row', ratio: 0.5, a: area('a'), b: area('n') };
	const theirs = layout([{ id: 'w1', root: split }]);
	assert.deepEqual(rebaseLayout(base, ours, theirs), theirs);
});

test('where both changed the same value, this tab’s wins; a list without ids is a value', () => {
	const base = { places: { bookmarks: ['/a'] }, active: 'w1' };
	const ours = { places: { bookmarks: ['/a', '/b'] }, active: 'w2' };
	const theirs = { places: { bookmarks: ['/c'] }, active: 'w3', whats_new: 'x' };
	assert.deepEqual(rebaseLayout(base, ours, theirs), { places: { bookmarks: ['/a', '/b'] }, active: 'w2', whats_new: 'x' });
});

test('nothing changed here leaves theirs as it is, and theirs is never changed in place', () => {
	const base = layout([{ id: 'w1', root: area('a') }]);
	const theirs = layout([{ id: 'w1', root: area('a', 9) }]);
	const before = JSON.stringify(theirs);
	assert.deepEqual(rebaseLayout(base, structuredClone(base), theirs), theirs);
	const ours = layout([{ id: 'w1', root: area('a', 2) }]);
	rebaseLayout(base, ours, theirs);
	assert.equal(JSON.stringify(theirs), before);
});

/* A saved layout read as far as it can be (`normalize.ts`). Run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { normalizeLayout } from './normalize.ts';

const known = new Set(['info', 'node', 'dashboard']);
let n = 0;
const fresh = (p: string) => `${p}_new${++n}`;
const leaf = (id: string, type = 'info') => ({ kind: 'area', id, type, spaces: {} });
const split = (id: string, a: unknown, b: unknown) => ({ kind: 'split', id, dir: 'row', ratio: 0.5, a, b });
const ws = (id: string, root: unknown, extra = {}) => ({ id, name: id, root, ...extra });
const norm = (raw: unknown) => normalizeLayout(structuredClone(raw), known, fresh);

test('a sound layout is read as it is', () => {
	const raw = { version: 1, active: 'w', workspaces: [ws('w', split('s', leaf('a'), leaf('b', 'node')))] };
	const got = norm(raw)!;
	assert.equal(got.repaired, false);
	assert.deepEqual(got.layout, raw);
});

test('a layout that cannot be used at all gives nothing', () => {
	for (const raw of [null, [], { version: 2, workspaces: [ws('w', leaf('a'))], active: 'w' }, { version: 1, workspaces: [], active: 'w' }, { version: 1, workspaces: null }, { version: 1, workspaces: [null, 3] }]) {
		assert.equal(norm(raw), null, JSON.stringify(raw));
	}
});

test('malformed workspaces are dropped and the rest kept', () => {
	const got = norm({ version: 1, active: 'gone', workspaces: [null, ws('w', leaf('a')), ws('w', leaf('b'))] })!;
	assert.equal(got.repaired, true);
	assert.equal(got.layout.workspaces.length, 2);
	const ids = got.layout.workspaces.map((w) => w.id);
	assert.equal(new Set(ids).size, 2);
	assert.equal(got.layout.active, 'w');
});

test('an unknown editor shows as Info, a split missing a part is its other part', () => {
	const got = norm({ version: 1, active: 'w', workspaces: [ws('w', split('s', leaf('a', 'hologram'), null)), ws('x', { kind: 'split', id: 's2', a: null, b: null })] })!;
	assert.equal(got.repaired, true);
	const [w, x] = got.layout.workspaces as { root: { kind: string; type?: string } }[];
	assert.deepEqual([w.root.kind, w.root.type], ['area', 'info']);
	// Nothing left to draw: an Info area, so there is a way to add areas.
	assert.deepEqual([x.root.kind, x.root.type], ['area', 'info']);
});

test('odd parts are mended: maximized, duplicate area ids, a numeric state', () => {
	const got = norm({ version: 1, active: 'w', workspaces: [ws('w', split('s', leaf('a'), leaf('a')), { maximized: 'nowhere' })] })!;
	const w = got.layout.workspaces[0] as { maximized: unknown; root: { a: { id: string }; b: { id: string } } };
	assert.equal(w.maximized, null);
	assert.notEqual(w.root.a.id, w.root.b.id);
	const spaces = norm({ version: 1, active: 'w', workspaces: [ws('w', { ...leaf('a'), spaces: 5, back: 'x' })] })!;
	assert.deepEqual((spaces.layout.workspaces[0] as { root: { spaces: unknown } }).root.spaces, {});
});

test('a canvas keeps its sound windows and notes', () => {
	const canvas = { windows: [{ id: 'win', x: 0, y: 0, w: 10, h: 10, root: leaf('a') }, { id: 'bad', root: null }, null], notes: [{ id: 'n', x: 0, y: 0, w: 1, h: 1, text: '' }, 7], view: { x: 0, y: 0, zoom: 1 } };
	const got = norm({ version: 1, active: 'c', workspaces: [{ id: 'c', name: 'C', canvas }] })!;
	const c = (got.layout.workspaces[0] as { canvas: { windows: unknown[]; notes: unknown[] } }).canvas;
	assert.equal(got.repaired, true);
	assert.equal(c.windows.length, 1);
	assert.equal(c.notes.length, 1);
});

test('a layout nested a thousand splits deep is read without recursion', () => {
	let root: unknown = leaf('leaf');
	for (let i = 0; i < 1000; i++) root = split(`s${i}`, root, leaf(`b${i}`));
	const got = norm({ version: 1, active: 'w', workspaces: [ws('w', root)] })!;
	assert.equal(got.repaired, false);
});

/* Frames on a canvas (docs/editors/window/canvas-items.md#frames-on-a-canvas), run by `npm run
 * test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { around, fitFrames, fitted, frameTree, joins, withContents } from './frames.ts';

const box = (id: string, x: number, y: number, w: number, h: number, frame?: string) => ({ id, x, y, w, h, ...(frame ? { frame } : {}) });

test('a frame moved takes what is in it, and what is in a frame inside it', () => {
	const frames = [box('f', 0, 0, 500, 400), box('g', 10, 10, 200, 200, 'f')];
	const items = [...frames, box('a', 20, 20, 10, 10, 'g'), box('b', 300, 10, 10, 10, 'f'), box('c', 0, 0, 10, 10), box('d', 0, 0, 10, 10, 'gone')];
	assert.deepEqual([...withContents(['f'], items, frames)].sort(), ['a', 'b', 'f', 'g']);
	assert.deepEqual([...withContents(['g'], items, frames)].sort(), ['a', 'g']);
});

test('a frame fits round what is in it, inner frames first; an empty one keeps its size', () => {
	const frames = [box('f', 0, 0, 10, 10), box('g', 0, 0, 10, 10, 'f'), box('empty', 5, 5, 900, 600)];
	const items = [...frames, box('a', 100, 100, 100, 50, 'g'), box('b', 400, 100, 50, 50, 'f')];
	const r = fitted(frames, items, 10);
	assert.deepEqual(r.get('g'), { x: 90, y: 90, w: 120, h: 70 });
	assert.deepEqual(r.get('f'), { x: 80, y: 80, w: 380, h: 90 });
	assert.equal(r.has('empty'), false);
	const canvas = { windows: [box('w', 0, 0, 100, 100, 'empty')], notes: frames.map((f) => ({ ...f, kind: 'frame' })) };
	fitFrames(canvas, 10);
	assert.deepEqual(canvas.notes[2], { id: 'empty', x: -10, y: -10, w: 120, h: 120, kind: 'frame' });
});

test('let go inside a frame, a note joins the innermost; never out of its own, and frames join none', () => {
	const frames = [box('f', 0, 0, 1000, 1000), box('g', 100, 100, 300, 300, 'f'), box('h', 2000, 0, 500, 500)];
	const moved = [box('a', 150, 150, 50, 50), box('b', 2100, 100, 50, 50, 'f'), box('c', 500, 500, 50, 50, 'f'), box('d', 150, 150, 50, 50, 'f'), box('h', 0, 0, 10, 10)];
	assert.deepEqual([...joins(moved, frames, new Set(moved.map((m) => m.id)))], [['a', 'g'], ['d', 'g']]);
	// Not into a frame that's moving with it.
	assert.deepEqual([...joins([box('a', 150, 150, 50, 50)], frames, new Set(['a', 'g']))], [['a', 'f']]);
});

test('the frames as a tree by which each is in, each level by label', () => {
	const tree = frameTree([
		{ ...box('outer', 0, 0, 1000, 1000), label: 'Outer' },
		{ ...box('mid', 10, 10, 500, 500, 'outer'), label: 'Mid' },
		{ ...box('inner', 20, 20, 100, 100, 'mid'), label: 'Inner' },
		{ ...box('apart', 2000, 0, 100, 100, 'gone'), label: 'Apart' }
	]);
	assert.deepEqual(tree.map((f) => f.label), ['Apart', 'Outer']);
	assert.equal(tree[1].children[0].label, 'Mid');
	assert.equal(tree[1].children[0].children[0].label, 'Inner');
});

test('frames in a loop are each shown once', () => {
	const tree = frameTree([{ ...box('b', 0, 0, 10, 10, 'a'), label: 'B' }, { ...box('a', 0, 0, 10, 10, 'b'), label: 'A' }]);
	assert.deepEqual(tree.map((f) => f.id), ['a', 'b']);
});

test('a frame round boxes, clear of them', () => {
	assert.deepEqual(around([box('a', 0, 0, 100, 100), box('b', 200, 50, 100, 100)], 40), { x: -40, y: -40, w: 380, h: 230 });
});

/* A canvas's stack (docs/editors/window/canvas-items.md#order-on-a-canvas), run by `npm run
 * test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { CanvasWindow } from '../layout.svelte.ts';
import { frontWindow, layers, reorder, stackOf } from './stack.ts';

const box = { x: 0, y: 0, w: 10, h: 10 };
const win = (id: string) => ({ id, ...box, root: { kind: 'area', id: `a-${id}`, type: 'node', spaces: {} } }) as unknown as CanvasWindow;
const note = (id: string) => ({ id, ...box, text: '' });

test('a canvas from before the stack has its notes under its windows, in their own order', () => {
	assert.deepEqual(stackOf({ windows: [win('w1'), win('w2')], notes: [note('n1'), note('n2')] }), ['n1', 'n2', 'w1', 'w2']);
});

test('the order kept comes first, without what has gone; what it lacks goes on top', () => {
	const canvas = { windows: [win('w1'), win('w2')], notes: [note('n1'), note('n2')], order: ['w2', 'gone', 'n2', 'w1', 'w2'] };
	assert.deepEqual(stackOf(canvas), ['w2', 'n2', 'w1', 'n1']);
	assert.equal(frontWindow(canvas)!.id, 'w1');
});

test('frames lie behind everything, the larger behind', () => {
	const frame = (id: string, w: number) => ({ id, x: 0, y: 0, w, h: w, text: '', kind: 'frame' as const });
	const canvas = { windows: [win('w1')], notes: [note('n1'), frame('small', 10), frame('big', 100)], order: ['w1', 'small', 'n1', 'big'] };
	assert.deepEqual(stackOf(canvas), ['big', 'small', 'w1', 'n1']);
});

test('Bring to Front and Send to Back keep the moved in their order', () => {
	const s = ['a', 'b', 'c', 'd', 'e'];
	assert.deepEqual(reorder(s, ['b', 'd'], 'front'), ['a', 'c', 'e', 'b', 'd']);
	assert.deepEqual(reorder(s, ['b', 'd'], 'back'), ['b', 'd', 'a', 'c', 'e']);
});

test('Bring Forward and Send Backward move each one place past the next not moved', () => {
	const s = ['a', 'b', 'c', 'd', 'e'];
	assert.deepEqual(reorder(s, ['b', 'c'], 'forward'), ['a', 'd', 'b', 'c', 'e']);
	assert.deepEqual(reorder(s, ['e'], 'forward'), s);
	assert.deepEqual(reorder(s, ['c', 'd'], 'backward'), ['a', 'c', 'd', 'b', 'e']);
	assert.deepEqual(reorder(s, ['a'], 'backward'), s);
});

test('the annotations lie just under the backmost window they touch, over everything touching none', () => {
	const far = { ...win('far'), x: 1000 };
	const mark = { x: 5, y: 5, w: 2, h: 2 };
	const { z, strokes, top } = layers({ windows: [far, win('w')] }, ['n1', 'far', 'w', 'n2'], [mark]);
	assert.ok(z.get('far')! < strokes && strokes < z.get('w')! && z.get('w')! < z.get('n2')!);
	assert.ok(top > z.get('n2')!);
	// A ring round a new note, clear of every window, is over it.
	const clear = layers({ windows: [win('w')] }, ['w', 'n1'], [{ ...mark, x: 500 }]);
	assert.ok(clear.strokes > clear.z.get('n1')!);
	// Just above a window, it touches its title bar.
	const bar = layers({ windows: [win('w')] }, ['w', 'n1'], [{ ...mark, y: -10 }]);
	assert.ok(bar.strokes < bar.z.get('w')!);
	const none = layers({ windows: [] }, ['n1', 'n2']);
	assert.ok(none.strokes > none.z.get('n2')!);
});

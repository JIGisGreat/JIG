/* How many undo steps are kept (docs/editors/window/saving-and-undo.md#undo), run by `npm run
 * test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { aboutAll, forgotten, isAbout, kept, UNDO_MEMORY, UNDO_STEPS, without } from './undo-kept.ts';

const MB = 1024 * 1024;
const steps = (sizes: (number | undefined)[]) => sizes.map((size, n) => ({ n, size }));
const ns = (list: { n: number }[]) => list.map((s) => s.n);

test('the latest 32 steps are kept', () => {
	assert.deepEqual(ns(kept(steps(Array(UNDO_STEPS + 5).fill(undefined)))), Array.from({ length: UNDO_STEPS }, (_, i) => i + 5));
	assert.deepEqual(ns(kept(steps([1, 2, 3]))), [0, 1, 2]);
});

test('past the memory limit the oldest steps are forgotten', () => {
	// 32 steps of a 20 MB workbook keep the latest 12, 240 MB.
	const held = kept(steps(Array(UNDO_STEPS).fill(20 * MB)));
	assert.equal(held.length, Math.floor(UNDO_MEMORY / (20 * MB)));
	assert.equal(held.at(-1)?.n, UNDO_STEPS - 1);
	// Steps keeping nothing count for nothing.
	assert.deepEqual(ns(kept(steps([200 * MB, undefined, 50 * MB, undefined]))), [0, 1, 2, 3]);
	assert.deepEqual(ns(kept(steps([200 * MB, undefined, 57 * MB, undefined]))), [1, 2, 3]);
});

test('the latest step is kept however much it holds', () => {
	assert.deepEqual(ns(kept(steps([10 * MB, 300 * MB]))), [1]);
	assert.deepEqual(ns(kept(steps([300 * MB]))), [0]);
});

test('a step made of several is about each of their keys, and forgotten with any of them', () => {
	const pin = aboutAll([{ about: 'chat:a' }, { about: 'chat:b' }, {}, { about: ['chat:b', 'chat:c'] }]);
	assert.deepEqual(pin, ['chat:a', 'chat:b', 'chat:c']);
	assert.equal(aboutAll([{}, {}]), undefined);
	const list = [{ n: 0, about: 'chat:x' }, { n: 1, about: pin }, { n: 2 }, { n: 3, about: 'chat:b' }];
	// Deleting chat b forgets the grouped step and its own; Undo was past them both.
	const left = forgotten(list, 4, 'chat:b');
	assert.deepEqual(ns(left.steps), [0, 2]);
	assert.equal(left.at, 2);
	// Undo was before the grouped step: what's undone stays where it was.
	assert.deepEqual(forgotten(list, 1, 'chat:c'), { steps: [list[0], list[2], list[3]], at: 1 });
	assert.ok(isAbout({ about: pin }, 'chat:a') && !isAbout({ about: 'chat:a' }, 'chat:ab'));
});

test('a step taken out keeps Undo at the step before it, or Redo at the one after', () => {
	const [a, b, c] = ['a', 'b', 'c'];
	// One that couldn't be undone, the latest applied.
	assert.deepEqual(without([a, b, c], 2, b), { steps: [a, c], at: 1 });
	// One that couldn't be redone, the next to be.
	assert.deepEqual(without([a, b, c], 1, b), { steps: [a, c], at: 1 });
	assert.deepEqual(without([a, b], 1, c), { steps: [a, b], at: 1 });
});

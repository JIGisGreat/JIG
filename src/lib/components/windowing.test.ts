/* A long ListView's rows drawn only where they're in view (./windowing.ts), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { revealAt, windowOf } from './windowing.ts';

test('the rows in view and the margin past each edge', () => {
	// 500 rows 25 px apart, a view 400 px tall from the top, 100 px past each edge.
	assert.deepEqual(windowOf(0, 400, 25, 500, 100), { start: 0, end: 20 });
	assert.deepEqual(windowOf(1000, 400, 25, 500, 100), { start: 36, end: 60 });
	// A row cut by the view's edge is drawn.
	assert.deepEqual(windowOf(1010, 400, 25, 500, 0), { start: 40, end: 57 });
});

test('the ends: never before the first row nor past the last', () => {
	assert.deepEqual(windowOf(12400, 400, 25, 500, 100), { start: 492, end: 500 });
	assert.deepEqual(windowOf(20000, 400, 25, 500, 100), { start: 500, end: 500 });
	// The list starts below the top of the view: the rows that reach into it.
	assert.deepEqual(windowOf(-300, 400, 25, 500, 0), { start: 0, end: 4 });
	assert.deepEqual(windowOf(-600, 400, 25, 500, 100), { start: 0, end: 0 });
});

test('nothing to draw, or no height known yet: every row', () => {
	assert.deepEqual(windowOf(0, 400, 25, 0, 100), { start: 0, end: 0 });
	assert.deepEqual(windowOf(0, 400, 0, 30, 100), { start: 0, end: 30 });
	assert.deepEqual(windowOf(0, 400, Number.NaN, 30, 100), { start: 0, end: 30 });
});

test('fractional heights (1.6rem at a scaled rem) keep their place', () => {
	const pitch = 25.6;
	const { start, end } = windowOf(pitch * 300, pitch * 10, pitch, 500, 0);
	assert.equal(start, 300);
	assert.equal(end, 310);
});

test('a row brought into view by the least scroll, below the heading that stays at the top', () => {
	// The rows start 40 px into what scrolls; the view is 400 tall; the heading covers 26.
	assert.equal(revealAt(5, 25, 0, 40, 400, 26), null);
	// Below the view: its bottom at the view's bottom.
	assert.equal(revealAt(100, 25, 0, 40, 400, 26), 40 + 101 * 25 - 400);
	// Above it, or under the heading: its top just below the heading.
	assert.equal(revealAt(10, 25, 2000, 40, 400, 26), 40 + 250 - 26);
	assert.equal(revealAt(0, 25, 2000, 40, 400, 26), 14);
	// Never scrolled before the start.
	assert.equal(revealAt(0, 25, 50, 0, 400, 26), 0);
	// Half under the heading counts as hidden.
	assert.equal(revealAt(4, 25, 80, 0, 400, 26), 74);
});

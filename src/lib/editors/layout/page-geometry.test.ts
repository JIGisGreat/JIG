/* Placing components on a fixed-size page (./page-geometry.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { alignBoxes, newBox, resize, sizeId, snapMove, snapTargets } from './page-geometry.ts';

const A4 = { w: 794, h: 1123 };

test('a page size is named when it is one offered', () => {
	assert.equal(sizeId(A4), 'a4');
	assert.equal(sizeId({ w: 1280, h: 720 }), 'slides-16-9');
	assert.equal(sizeId({ w: 500, h: 500 }), 'custom');
	assert.equal(sizeId(null), 'none');
});

test('a moved box snaps to the page and the others, with guides', () => {
	const targets = snapTargets(A4, [{ x: 100, y: 100, w: 200, h: 50 }]);
	// Its left edge 4 from the other's left: it moves to it.
	let got = snapMove({ x: 104, y: 500, w: 80, h: 40 }, targets, 6);
	assert.deepEqual([got.box.x, got.box.y], [100, 500]);
	assert.ok(got.guides.some((g) => g.axis === 'x' && g.at === 100));
	// Its centre near the page's: it's centred.
	got = snapMove({ x: 355, y: 700, w: 80, h: 40 }, targets, 6);
	assert.equal(got.box.x, 357);
	// Not snapping (Ctrl), it stays and shows none.
	got = snapMove({ x: 104, y: 500, w: 80, h: 40 }, targets, 0);
	assert.deepEqual([got.box.x, got.guides.length], [104, 0]);
});

test('a handle moves its edges only, snapped, and no smaller than the least', () => {
	const from = { x: 100, y: 100, w: 200, h: 100 };
	assert.deepEqual(resize(from, 'se', 30, 20).box, { x: 100, y: 100, w: 230, h: 120 });
	assert.deepEqual(resize(from, 'w', -10, 99).box, { x: 90, y: 100, w: 210, h: 100 });
	assert.deepEqual(resize(from, 'n', 0, 500).box, { x: 100, y: 192, w: 200, h: 8 });
	const snapped = resize(from, 'e', 95, 0, snapTargets(A4, []), 6);
	assert.deepEqual(snapped.box, { x: 100, y: 100, w: 297, h: 100 });
	assert.ok(snapped.guides.some((g) => g.axis === 'x' && g.at === 397));
});

test('one is aligned with the page, several with each other, and spread evenly', () => {
	assert.deepEqual(alignBoxes({ a: { x: 10, y: 20, w: 94, h: 23 } }, 'centre', A4).a, { x: 350, y: 20, w: 94, h: 23 });
	const boxes = { a: { x: 10, y: 0, w: 50, h: 10 }, b: { x: 100, y: 40, w: 20, h: 30 }, c: { x: 300, y: 10, w: 40, h: 10 } };
	assert.deepEqual(Object.values(alignBoxes(boxes, 'right', A4)).map((b) => b.x), [290, 320, 300]);
	// Gaps of 330 - 110 = 220 shared out: 110 each.
	const spread = alignBoxes(boxes, 'across', A4);
	assert.deepEqual([spread.a.x, spread.b.x, spread.c.x], [10, 170, 300]);
});

test('a new one is centred, then put under what it would cover', () => {
	const first = newBox(A4, []);
	assert.deepEqual(first, { x: 237, y: 482, w: 320, h: 160 });
	const second = newBox(A4, [first]);
	assert.deepEqual(second, { x: 237, y: 658, w: 320, h: 160 });
	// Past one of another size too, not only one at the same spot.
	const third = newBox(A4, [first, second, { x: 200, y: 834, w: 400, h: 40 }]);
	assert.deepEqual(third, { x: 237, y: 890, w: 320, h: 160 });
	// The bottom full: from the top.
	assert.deepEqual(newBox(A4, [first, second, third]), { x: 237, y: 0, w: 320, h: 160 });
	// The page full: a step from the one at the centre.
	const full = { x: 0, y: 0, w: 794, h: 1123 };
	assert.deepEqual(newBox(A4, [full, first]), { x: 261, y: 506, w: 320, h: 160 });
});

/* A pie's layout (`pie-menu.ts`): Blender's slice order, the slice a direction points to and
   the keys that pick one, run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { PIE_ANGLES, PIE_CLOCKWISE, PIE_NUMBERS, rowWidth, sliceAt, sliceForKey, slotPoint, wedgePath } from './pie-menu.ts';

test("slices go in Blender's order: left, right, bottom, top, then the corners", () => {
	const at = (i: number) => {
		const p = slotPoint(i, 10);
		return [Math.round(p.x) + 0, Math.round(p.y) + 0];
	};
	assert.deepEqual([0, 1, 2, 3].map(at), [[-10, 0], [10, 0], [0, 10], [0, -10]]);
	assert.deepEqual([4, 5, 6, 7].map(at), [[-7, -7], [7, -7], [-7, 7], [7, 7]]);
	assert.equal(new Set(PIE_ANGLES).size, 8);
});

test('the slots listed clockwise from the top: each 45° on from the one before, every slot once', () => {
	assert.deepEqual(PIE_CLOCKWISE.map((i) => PIE_ANGLES[i]), [270, 315, 0, 45, 90, 135, 180, 225]);
	assert.deepEqual(PIE_CLOCKWISE.map((i) => PIE_NUMBERS[i]), [8, 9, 6, 3, 2, 1, 4, 7]);
	assert.equal(new Set(PIE_CLOCKWISE).size, 8);
});

test('the pointer picks the slice nearest its direction, of those there, past the threshold', () => {
	assert.equal(sliceAt(-50, 0, 8, 12), 0);
	assert.equal(sliceAt(50, 2, 8, 12), 1);
	assert.equal(sliceAt(0, 50, 8, 12), 2);
	assert.equal(sliceAt(0, -50, 8, 12), 3);
	assert.equal(sliceAt(0, -50, 8, 12, (i) => i !== 3), 4); // the top empty: the nearest with an item (top-left, first of two as near)
	assert.equal(sliceAt(-40, -40, 8, 12), 4);
	assert.equal(sliceAt(40, 40, 8, 12), 7);
	assert.equal(sliceAt(3, 4, 8, 12), -1); // within the threshold: none
	assert.equal(sliceAt(-40, -40, 2, 12), 0); // top-left with only left and right: left
	assert.equal(sliceAt(0, -50, 3, 12), 0); // top with left, right, bottom: the first nearest
	assert.equal(sliceAt(0, 50, 0, 12), -1);
});

test("each slice's number is the number pad's key in its direction, on either row of keys", () => {
	assert.deepEqual([...PIE_NUMBERS], [4, 6, 2, 8, 7, 9, 1, 3]);
	assert.equal(sliceForKey('Digit4', 8), 0); // left
	assert.equal(sliceForKey('Numpad4', 8), 0);
	assert.equal(sliceForKey('Digit8', 8), 3); // top
	assert.equal(sliceForKey('Numpad8', 8), 3);
	assert.equal(sliceForKey('Digit3', 8), 7); // bottom-right
	assert.equal(sliceForKey('Numpad1', 8), 6); // bottom-left
	assert.equal(sliceForKey('Digit6', 2), 1); // right, of two
	assert.equal(sliceForKey('Digit2', 2), -1); // bottom, not there
	assert.equal(sliceForKey('Digit5', 8), -1); // the centre
	assert.equal(sliceForKey('Digit0', 8), -1);
	assert.equal(sliceForKey('KeyQ', 8), -1);
});

test("a name's row fits inside its wedge: the top's is narrower than the sides'", () => {
	const row = (i: number, dy: number) => {
		const p = slotPoint(i, 125);
		return rowWidth(i, p.x, p.y + dy, p.y + dy + 16, 74, 176, 7);
	};
	const top = row(3, 6);
	assert.ok(top > 40 && top < row(0, 6), `top ${top}, left ${row(0, 6)}`);
	// Every point of the row is inside the wedge's share of the ring.
	const p = slotPoint(3, 125);
	for (const x of [p.x - top / 2, p.x + top / 2]) assert.equal(sliceAt(x, p.y + 6, 8, 74), 3);
});

test('a wedge is a closed ring sector', () => {
	const d = wedgePath(1, 40, 100, 4);
	assert.match(d, /^M [-\d. ]+ L [-\d. ]+ A 96 96 0 0 1 [-\d. ]+ L [-\d. ]+ A 44 44 0 0 0 [-\d. ]+ Z$/);
	// The right slice's wedge stays on the right.
	const xs = [...d.matchAll(/(-?\d+\.\d+) (-?\d+\.\d+)/g)].map((m) => Number(m[1]));
	assert.ok(xs.every((x) => x > 0));
});

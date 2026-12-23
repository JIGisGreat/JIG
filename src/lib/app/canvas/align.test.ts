/* Align and distribute (docs/editors/window/canvas-items.md#align-and-distribute), run by `npm run
 * test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { aligned } from './align.ts';

const a = { id: 'a', x: 0, y: 10, w: 100, h: 50 };
const b = { id: 'b', x: 300, y: 0, w: 40, h: 200 };
const c = { id: 'c', x: 150, y: 40, w: 60, h: 20 };

test('lined up by an edge of the box round them all, the other axis left as it was', () => {
	const left = aligned([a, b, c], 'left');
	assert.deepEqual([...left.values()], [{ x: 0, y: 10 }, { x: 0, y: 0 }, { x: 0, y: 40 }]);
	assert.deepEqual(aligned([a, b, c], 'right').get('a'), { x: 240, y: 10 });
	assert.deepEqual(aligned([a, b, c], 'bottom').get('c'), { x: 150, y: 180 });
	assert.deepEqual(aligned([a, b, c], 'top').get('b'), { x: 300, y: 0 });
});

test('lined up by their middles, the box round them all', () => {
	assert.deepEqual(aligned([a, b], 'centre').get('a'), { x: 120, y: 10 });
	assert.deepEqual(aligned([a, b], 'middle').get('a'), { x: 0, y: 75 });
});

test('spaced evenly: the first and last stay, the gaps the same in the order of their middles', () => {
	const across = aligned([b, a, c], 'across');
	assert.deepEqual(across.get('a'), { x: 0, y: 10 });
	assert.deepEqual(across.get('b'), { x: 300, y: 0 });
	// 340 wide, 200 of it filled: two gaps of 70.
	assert.deepEqual(across.get('c'), { x: 170, y: 40 });
	assert.equal(aligned([a, b], 'down').size, 0);
});

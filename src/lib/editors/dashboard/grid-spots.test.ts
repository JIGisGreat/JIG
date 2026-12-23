/* Where placements go on a dashboard's grid, run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Placement } from './dashboards.svelte.ts';
import { freeSpot, MAX_ROW, MAX_ROWS, settle } from './grid-spots.ts';

const placed = (id: string, x: number, y: number, w: number, h: number): Placement => ({
	id, source: 'area', x, y, w, h, title: '', values: {}, inputs: true, update: 'manual', every: 300
});

test('a free spot is the first gap, top to bottom, left to right', () => {
	const placements = [placed('a', 0, 0, 4, 2), placed('b', 0, 2, 6, 1)];
	assert.deepEqual(freeSpot({ columns: 6, placements }, 2, 2), { x: 4, y: 0 });
	assert.deepEqual(freeSpot({ columns: 6, placements }, 3, 1), { x: 0, y: 3 });
	assert.deepEqual(freeSpot({ columns: 6, placements: [] }, 9, 3), { x: 0, y: 0 });
});

test('a very tall placement is found past at once', () => {
	const placements = [placed('tall', 0, 0, 12, 500_000_000), placed('b', 0, 500_000_000, 4, 3)];
	const started = performance.now();
	// Past the last row a placement may start on: there, what's under it moved down.
	assert.deepEqual(freeSpot({ columns: 12, placements }, 4, 3), { x: 0, y: MAX_ROW });
	assert.ok(performance.now() - started < 50);
});

test('a placement is kept inside the rows the engine keeps, what it lands on moved down', () => {
	const low = placed('low', 0, MAX_ROW, 4, 3);
	const moved = settle([low, placed('m', 0, 0, 4, 3)], { ...placed('m', 0, 900_000, 4, 50_000) });
	const m = moved.find((p) => p.id === 'm')!;
	assert.deepEqual([m.y, m.h], [MAX_ROW, MAX_ROWS]);
	assert.equal(moved.find((p) => p.id === 'low')!.y, MAX_ROW + MAX_ROWS);
	// Room is found no lower than the last row, at a height a placement may take.
	const full = [placed('wide', 0, 0, 12, MAX_ROW + 5)];
	assert.deepEqual(freeSpot({ columns: 12, placements: full }, 4, 3), { x: 0, y: MAX_ROW });
	assert.deepEqual(freeSpot({ columns: 12, placements: [placed('a', 0, 0, 4, 2)] }, 4, 50_000), { x: 4, y: 0 });
});

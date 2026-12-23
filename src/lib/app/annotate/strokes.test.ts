/* Annotation strokes (docs/editors/annotations.md), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { erase, keptPoints, polyline, strokeBounds, thin, type Stroke } from './strokes.ts';

test('a freehand stroke is thinned to the points its shape needs', () => {
	const line = Array.from({ length: 50 }, (_, i) => ({ x: i, y: 0 }));
	assert.deepEqual(thin(line, 0.5), [line[0], line[49]]);
	const corner = [...line, ...Array.from({ length: 50 }, (_, i) => ({ x: 49, y: i + 1 }))];
	assert.equal(thin(corner, 0.5).length, 3);
});

test('a lone point is kept as a dot, and a line as drawn', () => {
	assert.deepEqual(keptPoints([{ x: 1, y: 2 }], 1), [1, 2, 1, 2]);
	assert.deepEqual(keptPoints([{ x: 0, y: 0 }, { x: 5, y: 1 }, { x: 10, y: 0 }], 1, false), [0, 0, 5, 1, 10, 0]);
});

test('the eraser cuts a stroke where it touches, the rest kept as strokes of their own', () => {
	const s: Stroke = { id: 'a', points: [0, 0, 100, 0], colour: 'red' };
	let n = 0;
	const out = erase([s], { x: 50, y: 0 }, 10, () => `n${++n}`);
	assert.equal(out.length, 2);
	assert.equal(out[0].id, 'a');
	assert.equal(out[1].id, 'n1');
	assert.equal(out[1].colour, 'red');
	assert.ok(out[0].points.at(-2)! < 41 && out[0].points.at(-2)! > 30);
	assert.ok(out[1].points[0] > 59 && out[1].points[0] < 70);
	assert.equal(out[1].points.at(-2), 100);
});

test('a stroke the eraser doesn’t reach is left, and one wholly under it goes', () => {
	const far: Stroke = { id: 'far', points: [0, 100, 50, 100] };
	const dot: Stroke = { id: 'dot', points: [5, 5, 5, 5] };
	const strokes = [far];
	assert.equal(erase(strokes, { x: 0, y: 0 }, 10, () => 'x'), strokes);
	assert.deepEqual(erase([far, dot], { x: 0, y: 0 }, 10, () => 'x'), [far]);
});

test('a stroke’s bounds take its width in, and its points draw as a polyline', () => {
	assert.deepEqual(strokeBounds({ id: 'a', points: [0, 0, 10, 20], thickness: 4 }), { x: -2, y: -2, w: 14, h: 24 });
	assert.equal(polyline([0, 0, 10, 20]), '0,0 10,20');
});

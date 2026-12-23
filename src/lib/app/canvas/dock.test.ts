/* Joining windows on a canvas (docs/editors/window/canvases.md), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { dockSide, joined } from './dock.ts';

const target = { x0: 0, y0: 0, x1: 400, y1: 200 };

test('the pointer near an edge inside a window picks that edge, and its middle none', () => {
	assert.equal(dockSide(target, { x: 390, y: 100 }, 20), 'e');
	assert.equal(dockSide(target, { x: 5, y: 100 }, 20), 'w');
	assert.equal(dockSide(target, { x: 200, y: 3 }, 20), 'n');
	assert.equal(dockSide(target, { x: 200, y: 195 }, 20), 's');
	assert.equal(dockSide(target, { x: 200, y: 100 }, 20), null);
	assert.equal(dockSide(target, { x: 410, y: 100 }, 20), null);
	// A small window keeps a middle: the reach is a quarter of it at most.
	assert.equal(dockSide(target, { x: 200, y: 60 }, 100), null);
});

test('a joined window grows by the other’s size, the split at their shares', () => {
	const moving = { x0: 900, y0: 900, x1: 1000, y1: 1300 };
	assert.deepEqual(joined(target, moving, 'e'), { box: { x0: 0, y0: 0, x1: 500, y1: 200 }, part: { x0: 400, y0: 0, x1: 500, y1: 200 }, ratio: 0.8 });
	assert.deepEqual(joined(target, moving, 'w'), { box: { x0: -100, y0: 0, x1: 400, y1: 200 }, part: { x0: -100, y0: 0, x1: 0, y1: 200 }, ratio: 0.2 });
	assert.deepEqual(joined(target, moving, 's').box, { x0: 0, y0: 0, x1: 400, y1: 600 });
	assert.equal(joined(target, moving, 'n').ratio, 400 / 600);
});

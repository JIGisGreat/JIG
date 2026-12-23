/* Lining windows up on a canvas (docs/editors/window/canvases.md), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { besides, guidesFor, linesOf, snap } from './guides.ts';

const other = { x0: 100, y0: 0, x1: 300, y1: 200 };

test('an edge close to another window’s snaps to it, and a guide shows them lined up', () => {
	const moving = { x0: 304, y0: 250, x1: 504, y1: 350 };
	const { dx, dy } = snap(linesOf(moving), [other], 6);
	assert.equal(dx, -4);
	assert.equal(dy, 0);
	const snapped = { x0: 300, y0: 250, x1: 500, y1: 350 };
	const guides = guidesFor(snapped, linesOf(snapped), [other]);
	assert.deepEqual(guides, [{ axis: 'x', at: 300, from: 0, to: 350 }]);
});

test('the closest line wins, and nothing past the tolerance snaps', () => {
	// Its middle (201) is 1 from theirs, its edges 4 and 2 from theirs.
	assert.equal(snap(linesOf({ x0: 104, y0: 400, x1: 298, y1: 500 }), [other], 6).dx, -1);
	assert.deepEqual(snap(linesOf({ x0: 320, y0: 400, x1: 420, y1: 500 }), [other], 6), { dx: 0, dy: 0 });
	// Resizing snaps only the edge dragged.
	assert.equal(snap({ x: [96], y: [] }, [other], 6).dx, 4);
});

test('a new window goes to the right of the one in use, past any in the way', () => {
	const from = { x0: 0, y0: 0, x1: 100, y1: 100 };
	assert.deepEqual(besides(from, 50, 50, [], 10), { x: 110, y: 0 });
	const blocking = { x0: 120, y0: 20, x1: 200, y1: 60 };
	assert.deepEqual(besides(from, 50, 50, [from, blocking], 10), { x: 210, y: 0 });
});

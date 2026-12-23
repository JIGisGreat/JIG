/* The Image Viewer's view (./image-view.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { all, fitted, half, panned, pixelAt, placed, ratio, zoomed } from './image-view.ts';

const view = { width: 1000, height: 500 };

test('Home zooms to the largest power of two that fits, Shift+Home to fit', () => {
	const big = { width: 4000, height: 1000 };
	assert.equal(all(big, view).zoom, 0.25);
	assert.equal(fitted(big, view).zoom, 0.2375);
	const small = { width: 100, height: 50 };
	assert.equal(all(small, view).zoom, 8);
	assert.deepEqual([all(small, view).x, all(small, view).y], [50, 25]);
});

test('zooming keeps the pixel under the pointer where it is', () => {
	const image = { width: 200, height: 100 };
	const v = { zoom: 1, x: 100, y: 50 };
	const at = { x: 700, y: 100 };
	const before = pixelAt(v, image, view, at);
	const after = zoomed(v, 4, view, at);
	assert.deepEqual(pixelAt(after, image, view, at), before);
	assert.equal(after.zoom, 4);
	assert.equal(zoomed(v, 10_000, view).zoom, 256);
});

test('a drag pans by its length at the zoom, and the image is placed from the centre', () => {
	const v = panned({ zoom: 2, x: 100, y: 50 }, 20, -10);
	assert.deepEqual(v, { zoom: 2, x: 90, y: 55 });
	assert.deepEqual(placed({ zoom: 2, x: 100, y: 50 }, { width: 200, height: 100 }, view), { left: 300, top: 150, width: 400, height: 200 });
	assert.equal(pixelAt({ zoom: 1, x: 0, y: 0 }, { width: 10, height: 10 }, view, { x: 0, y: 0 }), null);
});

test('a zoom is said as Blender says it', () => {
	assert.deepEqual([1, 4, 0.125, 0.3].map(ratio), ['1:1', '4:1', '1:8', '30%']);
});

test('a half float is read from its bits, as an EXR keeps it (F36b)', () => {
	assert.equal(half(0x3c00), 1);
	assert.equal(half(0x3800), 0.5);
	assert.equal(half(0xc000), -2);
	assert.equal(half(0x7bff), 65504);
	assert.equal(half(0x0001), 2 ** -24);
	assert.equal(half(0x7c00), Infinity);
	assert.ok(Number.isNaN(half(0x7e00)));
});

test('Home fits what an overlapping toolbar and sidebar leave, centred there', () => {
	const image = { width: 400, height: 200 };
	const inset = { left: 200, right: 100 };
	// 700 free of 1000: 400 wide fits at 1, the 500 high view at 2 (no margin kept).
	const v = all(image, view, inset);
	assert.equal(v.zoom, 1);
	// The free part's centre is 50 px right of the view's, so the image's centre is drawn there.
	const r = placed(v, image, view);
	assert.equal(r.left + r.width / 2, 550);
	const f = fitted(image, view, inset);
	assert.equal(f.zoom, 700 * 0.95 / 400);
});

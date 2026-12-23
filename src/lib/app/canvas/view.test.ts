/* A canvas's view (docs/editors/window/canvases.md), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BAR, MAX_ZOOM, MIN_ZOOM, OUTLINE_ZOOM, fitWindows, gridGap, isTrackpadScroll, meets, origin, panBy, revealRect, shownRect, toPlane, wheelFactor, zoomAt } from './view.ts';

const size = { w: 1000, h: 600 };
const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-9, `${a} ≠ ${b}`);

test("the view's point is drawn in its middle, at any zoom and scale", () => {
	for (const u of [1, 1.5]) {
		const view = { x: 200, y: -50, zoom: 0.4 };
		const at = origin(view, size, u);
		near(at.x + view.x * view.zoom * u, size.w / 2);
		near(at.y + view.y * view.zoom * u, size.h / 2);
		const p = toPlane(view, size, u, { x: 500, y: 300 });
		near(p.x, 200);
		near(p.y, -50);
	}
});

test('zooming keeps the point under the pointer where it is', () => {
	const view = { x: 120, y: 80, zoom: 1 };
	const pointer = { x: 820, y: 130 };
	const before = toPlane(view, size, 1.25, pointer);
	const next = zoomAt(view, size, 1.25, pointer, 2.5);
	const after = toPlane(next, size, 1.25, pointer);
	near(after.x, before.x);
	near(after.y, before.y);
	assert.equal(next.zoom, 2.5);
	assert.equal(zoomAt(view, size, 1, pointer, 100).zoom, MAX_ZOOM);
	assert.equal(zoomAt(view, size, 1, pointer, 0).zoom, MIN_ZOOM);
});

test('panning moves the plane with the pointer', () => {
	const view = { x: 0, y: 0, zoom: 0.5 };
	const next = panBy(view, 2, 100, -40);
	// 100 pixels at a half zoom and double scale is 100 units of the plane.
	assert.deepEqual(next, { x: -100, y: 40, zoom: 0.5 });
});

test('Zoom to Fit frames every window and the title bar above, never closer than 100%', () => {
	const windows = [
		{ id: 'a', x: 0, y: 0, w: 400, h: 300, root: { kind: 'area', id: 'x', type: 'node', spaces: {} } },
		{ id: 'b', x: 1600, y: 900, w: 400, h: 300, root: { kind: 'area', id: 'y', type: 'node', spaces: {} } }
	] as const;
	const view = fitWindows([...windows], size, 1);
	near(view.zoom, Math.min((0.92 * 1000) / 2000, (0.92 * 600 - BAR) / 1200));
	near(view.x, 1000);
	// Centred on the windows and the bar over the top one.
	near(view.y, 600 - BAR / (2 * view.zoom));
	assert.equal(fitWindows([windows[0]], size, 1).zoom, 1);
	assert.deepEqual(fitWindows([], size, 1), { x: 0, y: 0, zoom: 1 });
});

test("a trackpad's scroll pans and a mouse's wheel zooms", () => {
	assert.equal(isTrackpadScroll({ deltaX: 3, deltaY: 0, deltaMode: 0 }), true);
	assert.equal(isTrackpadScroll({ deltaX: 0, deltaY: 4.5, deltaMode: 0 }), true);
	assert.equal(isTrackpadScroll({ deltaX: 0, deltaY: 100, deltaMode: 0 }), false);
	assert.equal(isTrackpadScroll({ deltaX: 0, deltaY: 3, deltaMode: 1 }), false);
	assert.ok(wheelFactor(100, 0) < 1 && wheelFactor(-100, 0) > 1);
	near(wheelFactor(3, 1), wheelFactor(99, 0));
});

test('the grid never crowds', () => {
	for (const zoom of [MIN_ZOOM, 0.1, 0.3, 1, 4]) assert.ok(gridGap(zoom, 1) >= 12);
	assert.equal(gridGap(1, 1), 24);
});

test('going to a window leaves the view alone while it and its bar are in it', () => {
	const view = { x: 500, y: 300, zoom: 1 };
	const inside = { x: 100, y: 100, w: 300, h: 200 };
	assert.equal(revealRect(view, size, 1, inside), view);
	// Its bar would be off the top.
	assert.notEqual(revealRect(view, size, 1, { ...inside, y: 10 }), view);
	const far = revealRect(view, size, 1, { x: 5000, y: 0, w: 3000, h: 200 });
	near(far.x, 6500);
	assert.ok(far.zoom < 1);
});

test('going to a note, which has no title bar, centres on it alone', () => {
	const view = { x: 500, y: 300, zoom: 1 };
	// Its top in view: no bar above it to show.
	const top = { x: 100, y: 10, w: 300, h: 200 };
	assert.equal(revealRect(view, size, 1, top, 0), view);
	const to = revealRect(view, size, 1, { x: 5000, y: 0, w: 300, h: 200 }, 0);
	near(to.x, 5150);
	near(to.y, 100);
});

test('a window seen zoomed out past outlines is zoomed in to, up to 100%', () => {
	const view = { x: 0, y: 0, zoom: OUTLINE_ZOOM / 2 };
	const r = { x: 100, y: 100, w: 400, h: 300 };
	const to = revealRect(view, size, 1, r);
	assert.equal(to.zoom, 1);
	near(to.x, 300);
});

test('what is in view, and the windows that meet it, their bars included', () => {
	const view = { x: 0, y: 0, zoom: 0.5 };
	const r = shownRect(view, size, 1);
	assert.deepEqual(r, { x0: -1000, y0: -600, x1: 1000, y1: 600 });
	const wide = shownRect(view, size, 1, 0.25);
	near(wide.x1, 1500);
	assert.ok(meets(r, { x: 900, y: 0, w: 200, h: 100 }, 0.5));
	assert.ok(!meets(r, { x: 1100, y: 0, w: 200, h: 100 }, 0.5));
	// Only its bar is in view, above the window: BAR / zoom of the plane.
	assert.ok(meets(r, { x: 0, y: 600 + BAR, w: 200, h: 100 }, 0.5));
	assert.ok(!meets(r, { x: 0, y: 600 + 3 * BAR, w: 200, h: 100 }, 0.5));
});

/* A flowing page's width and zoom in the Layout Editor (./flow-view.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { flowWidth, flowZoom, MAX_ZOOM, MIN_ZOOM, previewWidth } from './flow-view.ts';

test('a width is kept by name, anything else is the area’s', () => {
	assert.equal(previewWidth('phone'), 'phone');
	assert.equal(previewWidth('desktop'), 'desktop');
	assert.equal(previewWidth('watch'), null);
	assert.equal(previewWidth(null), null);
	assert.equal(previewWidth(undefined), null);
});

test('fitted, a width wider than the view is zoomed to fit it, one that fits is at its size', () => {
	assert.equal(flowZoom(null, 'desktop', 640), 0.5);
	assert.equal(flowZoom(null, 'phone', 1000), 1);
	assert.equal(flowZoom(null, null, 640), 1);
	assert.equal(flowZoom(null, 'tablet', 0), 1);
});

test('a zoom of its own is kept, within the limits', () => {
	assert.equal(flowZoom(2, 'phone', 1000), 2);
	assert.equal(flowZoom(100, null, 1000), MAX_ZOOM);
	assert.equal(flowZoom(0, 'desktop', 1000), MIN_ZOOM);
});

test('the width is the one chosen, or the view’s at its zoom, as a browser’s zoom has it', () => {
	assert.equal(flowWidth('phone', 1000, 2), 390);
	assert.equal(flowWidth('tablet', 300, 0.5), 820);
	assert.equal(flowWidth(null, 800, 1), 800);
	assert.equal(flowWidth(null, 800, 0.5), 1600);
	assert.equal(flowWidth(null, 800, 2), 400);
	assert.equal(flowWidth(null, 0, 1), 1);
});

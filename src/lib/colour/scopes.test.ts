/* Scopes (./scopes.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { countScopes, shownBytes } from './scopes.ts';
import { VIEW_DEFAULTS } from './view-transform.ts';

/** Pixels as a canvas reads them, RGBA. */
const pixels = (...rgb: [number, number, number][]) => Uint8ClampedArray.from(rgb.flatMap((p) => [...p, 255]));

test('Standard at Exposure 0 shows a picture’s bytes as they are', () => {
	const shown = shownBytes(pixels([0, 0, 0], [12, 128, 255]), VIEW_DEFAULTS);
	assert.deepEqual([...shown], [0, 0, 0, 12, 128, 255]);
});

test('Exposure brightens what the scopes count, AgX a pixel at a time', () => {
	const brighter = shownBytes(pixels([64, 64, 64]), { ...VIEW_DEFAULTS, exposure: 1 });
	assert.ok(brighter[0] > 64);
	const agx = shownBytes(pixels([255, 0, 0]), { ...VIEW_DEFAULTS, view: 'agx' });
	assert.ok(agx[1] > 0, 'AgX desaturates a bright red');
});

test('black, white and grey land where the scopes draw them', () => {
	const s = countScopes(pixels([0, 0, 0], [255, 255, 255], [128, 128, 128], [255, 0, 0]), 2, VIEW_DEFAULTS, 11, 11);
	assert.equal(s.histogram.luma[0], 1);
	assert.equal(s.histogram.luma[255], 1);
	assert.equal(s.histogram.r[255], 2);
	// Black at the bottom of its column, white at the top of the next.
	assert.equal(s.waveform[10 * 2 + 0], 1);
	assert.equal(s.waveform[0 * 2 + 1], 1);
	// Greys at the vectorscope's centre; red up and to the left of it.
	assert.equal(s.vectorscope[5 * 11 + 5], 3);
	const red = [...s.vectorscope].findIndex((c, i) => c === 1 && i !== 5 * 11 + 5);
	assert.ok(red % 11 < 5 && Math.floor(red / 11) < 5);
});

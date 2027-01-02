/* A picture's Dim, Opacity and Blur as CSS (docs/editors/layout-editor/components/pictures.md#pictures), run
   by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { blurFilter, blurReach, blurVar, dimLayer, MAX_BLUR, pictureLook } from './picture-look.ts';

test('a whole, sharp picture has no style of its own', () => {
	assert.equal(pictureLook(100, 0), '');
	assert.equal(blurFilter(0), 'none');
});

test('opacity and blur are kept in their ranges, blur inside its edges', () => {
	assert.equal(pictureLook(40, 0), 'opacity: 0.4');
	assert.equal(pictureLook(-5, 0), 'opacity: 0');
	assert.equal(pictureLook(250, 0), '');
	assert.equal(pictureLook(100, 999), `filter: blur(${MAX_BLUR}px); clip-path: inset(0 round var(--radius-sm))`);
	assert.equal(pictureLook(Number.NaN, 3.6), 'filter: blur(4px); clip-path: inset(0 round var(--radius-sm))');
});

test('a blurred background reaches past its edges twice its blur', () => {
	assert.equal(blurReach(10), 20);
	assert.equal(blurReach(-3), 0);
	assert.equal(blurFilter(12), 'blur(12px)');
});

test("a page's or a component's picture: Dim a layer over it, Blur a custom property", () => {
	assert.equal(dimLayer(0), '');
	const half = 'color-mix(in srgb, var(--colour-bg-base) 50%, transparent)';
	assert.equal(dimLayer(50), `linear-gradient(${half}, ${half})`);
	assert.ok(dimLayer(400).includes(' 100%,'));
	assert.equal(blurVar(0), '');
	assert.equal(blurVar(12.4), '--picture-blur: 12px');
	assert.equal(blurVar(99), `--picture-blur: ${MAX_BLUR}px`);
});

/* The view transform's maths (./view-transform.ts), run by `npm run test:editor`. The GLSL is the
   same by hand; the browser suite reads it back from the canvas (e2e/image-viewer.spec.ts). */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { agx, displayed, toLinear, toSrgb, VIEW_DEFAULTS, VIEW_GLSL, viewUniforms } from './view-transform.ts';

const close = (a: number, b: number, by = 1e-3) => assert.ok(Math.abs(a - b) < by, `${a} isn't ${b}`);

test('Standard shows a picture as it was: sRGB made linear and back', () => {
	for (const byte of [0, 1, 64, 128, 200, 255]) {
		const [r] = displayed([toLinear(byte / 255), 0, 0], VIEW_DEFAULTS);
		close(r * 255, byte, 1e-6 * 255 + 1e-6);
	}
	close(toSrgb(0.18), 0.4613561, 1e-6);
});

test('Standard clips past 1, Raw shows the linear values, Exposure doubles them a stop', () => {
	displayed([4, 1, -1], VIEW_DEFAULTS).forEach((v, i) => close(v, [1, 1, 0][i], 1e-9));
	close(displayed([0.25, 0, 0], { ...VIEW_DEFAULTS, view: 'raw' })[0], 0.25);
	close(displayed([0.25, 0, 0], { view: 'raw', exposure: 1, gamma: 1 })[0], 0.5);
	close(displayed([0.25, 0, 0], { view: 'raw', exposure: -2, gamma: 1 })[0], 0.0625);
});

test('Gamma is a power of 1 / gamma on the display’s values', () => {
	close(displayed([0.25, 0, 0], { view: 'raw', exposure: 0, gamma: 2 })[0], 0.5);
	close(displayed([0.25, 0, 0], { view: 'raw', exposure: 0, gamma: 0.5 })[0], 0.0625);
});

test('AgX rolls highlights off rather than clipping, and keeps grey grey', () => {
	const grey = agx([0.18, 0.18, 0.18]);
	close(grey[0], grey[1]);
	close(grey[1], grey[2]);
	assert.ok(grey[0] > 0.4 && grey[0] < 0.65, `middle grey is ${grey[0]}`);
	const bright = agx([4, 4, 4])[0];
	const brighter = agx([16, 16, 16])[0];
	assert.ok(bright < brighter && brighter <= 1.01, `${bright}, ${brighter}`);
	assert.ok(agx([0, 0, 0])[0] < 0.01);
});

test('the uniforms and the GLSL agree on the order of the views', () => {
	assert.deepEqual(viewUniforms({ view: 'agx', exposure: 1, gamma: 2 }), { view: 1, exposure: 2, power: 0.5 });
	assert.match(VIEW_GLSL, /u_view == 1 \? agx\(lit\) : u_view == 2 \? lit/);
	assert.doesNotMatch(VIEW_GLSL, /undefined|NaN/);
});

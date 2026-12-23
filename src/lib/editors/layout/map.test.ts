/* A Map's embedded map (./map.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mapEmbed } from './map.ts';

const params = (url: string) => new URL(url).searchParams;

test('the box is around the place, narrower as it zooms in', () => {
	const near = params(mapEmbed(43.65, -79.38, 13, true));
	const [w, s, e, n] = near.get('bbox')!.split(',').map(Number);
	assert.ok(w < -79.38 && e > -79.38 && s < 43.65 && n > 43.65);
	assert.equal(near.get('marker'), '43.65,-79.38');
	const far = params(mapEmbed(43.65, -79.38, 3, false)).get('bbox')!.split(',').map(Number);
	assert.ok(far[2] - far[0] > e - w);
	assert.equal(params(mapEmbed(0, 0, 3, false)).get('marker'), null);
});

test('a place out of range is brought into it, and nonsense is the equator', () => {
	assert.equal(params(mapEmbed(95, 190, 40, true)).get('marker'), '85,-170');
	assert.equal(params(mapEmbed(Number.NaN, Number.NaN, Number.NaN, true)).get('marker'), '0,0');
	assert.ok(mapEmbed(0, 0, 1, true).startsWith('https://www.openstreetmap.org/export/embed.html?'));
});

/* The Media Player's frames and times (./video-time.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { frameAt, frameCount, marked, rateOf, timecode, timeOf, trimOf } from './video-time.ts';

test('a time is the frame it falls in, a frame start included', () => {
	assert.equal(frameAt(0.0399999, 25), 1, 'a frame time a little early is still that frame');
	assert.equal(frameAt(0, 25), 0);
	assert.equal(frameAt(0.04, 25), 1);
	assert.equal(frameAt(0.0395, 25), 0);
	assert.equal(frameAt(1 / 30 * 7, 30), 7);
	assert.equal(frameAt(1, 0), 24);
});

test('a seek lands in the middle of its frame, kept inside the media', () => {
	assert.equal(timeOf(0, 25, 10), 0.02);
	assert.equal(frameAt(timeOf(41, 25, 10), 25), 41);
	assert.equal(frameAt(timeOf(1000, 25, 10), 25), 249);
	assert.equal(timeOf(-3, 25, 10), 0.02);
	assert.equal(frameCount(10, 25), 250);
	assert.equal(rateOf(Number.NaN), 24);
});

test('timecode counts whole frames, HH:MM:SS:FF', () => {
	assert.equal(timecode(0, 25), '00:00:00:00');
	assert.equal(timecode(3661.5, 24), '01:01:01:12');
	assert.equal(timecode(1, 29.97), '00:00:00:29');
});

test('In and Out mark frames, Out included, and trim a strip to them', () => {
	assert.deepEqual(marked(null, null, 50), [0, 49]);
	assert.deepEqual(marked(10, 4, 50), [10, 10], 'an Out before In is In');
	assert.deepEqual(marked(10, 80, 50), [10, 49]);
	assert.deepEqual(trimOf(null, null, 25, 50), {}, 'the whole clip');
	assert.deepEqual(trimOf(10, 19, 25, 50), { from: 0.4, to: 0.8 });
	assert.deepEqual(trimOf(0, 49, 25, 50), {}, 'at its edges, as it is');
	assert.deepEqual(trimOf(null, 24, 25, 50), { to: 1 });
});

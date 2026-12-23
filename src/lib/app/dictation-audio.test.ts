/* Dictation's sound (docs/editors/window/status-bar.md#dictation): resampling, cutting, loudness
   and the WAV sent, run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { joined, loudness, quietest, RATE, Resampler, wav } from './dictation-audio.ts';

const tone = (rate: number, seconds: number, level = 0.5) =>
	Float32Array.from({ length: Math.round(rate * seconds) }, (_, i) => level * Math.sin((2 * Math.PI * 220 * i) / rate));

test('48 kHz and 44.1 kHz are made 16 kHz, the same in batches as at once', () => {
	for (const rate of [48000, 44100, RATE]) {
		const sound = tone(rate, 1);
		const once = new Resampler(rate).push(sound);
		assert.ok(Math.abs(once.length - RATE) <= 1, `${rate}: ${once.length}`);
		const r = new Resampler(rate);
		const batched = joined([0, 1000, 4096, 20000, sound.length].slice(1).map((end, i, ends) => r.push(sound.slice(i ? ends[i - 1] : 0, end))));
		assert.deepEqual(batched, once);
		// A 220 Hz tone keeps its loudness.
		assert.ok(Math.abs(loudness(once) - 0.5 / Math.SQRT2) < 0.01);
	}
});

test('a piece is cut at its quietest place near the end', () => {
	const sound = joined([tone(RATE, 3), new Float32Array(RATE / 10), tone(RATE, 0.6)]);
	const cut = quietest(sound, sound.length - RATE);
	assert.ok(cut > RATE * 3 && cut < RATE * 3.1, String(cut));
	assert.equal(loudness(new Float32Array(100)), 0);
	assert.equal(loudness(sound, 5, 5), 0);
});

test('samples are written as a 16-bit mono WAV at 16 kHz', () => {
	const bytes = wav(Float32Array.from([0, 1, -1, 2]));
	const v = new DataView(bytes.buffer);
	assert.equal(new TextDecoder().decode(bytes.slice(0, 4)), 'RIFF');
	assert.equal(new TextDecoder().decode(bytes.slice(8, 16)), 'WAVEfmt ');
	assert.equal(v.getUint32(24, true), RATE);
	assert.equal(v.getUint16(22, true), 1);
	assert.equal(v.getUint32(40, true), 8);
	assert.deepEqual([0, 1, 2, 3].map((i) => v.getInt16(44 + i * 2, true)), [0, 0x7fff, -0x8000, 0x7fff]);
});

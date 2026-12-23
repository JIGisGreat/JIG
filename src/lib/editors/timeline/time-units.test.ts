import assert from 'node:assert/strict';
import { test } from 'node:test';
import { nearestStep, said, stepFrames, stepsIn, ticks } from './time-units.ts';

const c = { rate: 24, tempo: 120, steps_per_beat: 4 };

test('a step is a beat over Steps per Beat, in frames', () => {
	assert.equal(stepFrames(c), 3);
	assert.equal(stepFrames({ rate: 25, tempo: 100, steps_per_beat: 4 }), 3.75);
});

test('a frame is said from 1, as seconds with frames over, and as beat.step', () => {
	assert.equal(said(0, 'frames', c), '1');
	assert.equal(said(24, 'seconds', c), '0:01');
	assert.equal(said(32, 'seconds', c), '0:01+08');
	assert.equal(said(1500, 'seconds', c), '1:02+12');
	assert.equal(said(0, 'steps', c), '1');
	assert.equal(said(3, 'steps', c), '1.2');
	assert.equal(said(12, 'steps', c), '2');
	assert.equal(said(13, 'steps', c), '2');
});

test('ticks are at least 64 pixels apart', () => {
	const f = ticks(0, 100, 4, 'frames', c);
	assert.deepEqual(f.slice(0, 3).map((x) => x.label), ['1', '20', '40']);
	const s = ticks(0, 240, 4, 'seconds', c);
	assert.deepEqual(s.slice(0, 3).map((x) => x.label), ['0:00', '0:01', '0:02']);
	// 4 px a frame, 12 frames a beat: a beat's 48 px, so two beats.
	const b = ticks(0, 100, 4, 'steps', c);
	assert.deepEqual(b.slice(0, 3).map((x) => [x.frame, x.label]), [[0, '1'], [24, '3'], [48, '5']]);
	// Zoomed in, steps.
	const n = ticks(0, 12, 16, 'steps', c);
	assert.deepEqual(n.slice(0, 3).map((x) => x.label), ['1', '1.3', '2']);
});

test('steps to snap to', () => {
	assert.equal(nearestStep(4, c), 3);
	assert.deepEqual(stepsIn(0, 10, c), [0, 3, 6, 9]);
	assert.deepEqual(stepsIn(0, 10, { rate: 24, tempo: 600, steps_per_beat: 8 }), []);
});

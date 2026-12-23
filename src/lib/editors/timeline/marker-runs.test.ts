import assert from 'node:assert/strict';
import { test } from 'node:test';
import { passed } from './marker-runs.ts';

const range = { start: 0, end: 100 };
const at = (frame: number, playing = true, moves = 0) => ({ frame, playing, moves });
const marks = [0, 10, 50, 99];

test('playing on passes the markers reached, each once', () => {
	assert.deepEqual(passed(at(5), at(10), marks, range), [10]);
	assert.deepEqual(passed(at(10), at(12), marks, range), []);
	assert.deepEqual(passed(at(12), at(60), marks, range), [50]);
});

test('starting on a marker plays it; round the loop passes the end and the start', () => {
	assert.deepEqual(passed(at(10, false), at(10), marks, range), [10]);
	assert.deepEqual(passed(at(10, false), at(11), marks, range), []);
	assert.deepEqual(passed(at(95), at(2), marks, range), [0, 99]);
});

test('a frame moved to, or a clock stopped, passes none', () => {
	assert.deepEqual(passed(at(5), at(60, true, 1), marks, range), []);
	assert.deepEqual(passed(at(5), at(60, false), marks, range), []);
});

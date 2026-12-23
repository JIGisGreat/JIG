/* The Video Sequencer's strips (./strips.ts), Preview (./compose.ts), waveforms (./waveform.ts),
   thumbnails (./frames.ts) and MIDI strips' notes (./notes.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileTime, fit, frameAt, near } from './compose.ts';
import { frameSize, frameSlots, roundStep } from './frames.ts';
import { noteBoxes, type Note } from './notes.ts';
import { columns, Gathering, waveSpan } from './waveform.ts';
import { collides, cuts, isMidiPath, meeting, moved, snapped, snapTargets, trimFrames, trimmed, withLinked, type Strip } from './strips.ts';

function strip(id: string, kind: Strip['kind'], channel: number, start: number, length: number, more: Partial<Strip> = {}): Strip {
	return {
		id, kind, channel, start, length, end: start + length, offset: 0, name: '', source: 'clip.mp4', colour: '', volume: 1, mute: false,
		link: null, media_length: 0, track: `${kind === 'sound' ? 'A' : 'V'}${channel}`, ...more
	};
}

const movie = strip('m', 'movie', 1, 0, 50, { link: 'l', media_length: 60 });
const sound = strip('s', 'sound', 1, 0, 50, { link: 'l', media_length: 60 });
const red = strip('c', 'colour', 1, 50, 25);

test('a strip brings those linked with it', () => {
	assert.deepEqual([...withLinked([movie, sound, red], ['m'])].sort(), ['m', 's']);
	assert.deepEqual([...withLinked([movie, sound, red], ['c'])], ['c']);
});

test('a move overlapping is seen, each section apart', () => {
	const all = [movie, sound, red];
	const ids = new Set(['m', 's']);
	assert.equal(collides(all, moved(all, ids, 10, 0)), true, 'the movie runs into the colour');
	assert.equal(collides(all, moved(all, ids, 75, 0)), false, 'end to end is fine');
	assert.equal(collides(all, moved(all, ids, -10, 0)), true, 'nor before frame 0');
	assert.equal(collides([movie, red], moved([movie, red], new Set(['c']), 0, 0)), false);
	// The sound's channel is its own: a sound strip in A1 doesn't block V1.
	assert.equal(collides([sound, red], moved([sound, red], new Set(['c']), -50, 0)), false);
});

test('a trim stays a frame long, inside its file', () => {
	assert.deepEqual(trimmed(movie, 'end', 20), { start: 0, length: 60, offset: 0 }, 'only to the file’s end');
	assert.deepEqual(trimmed(movie, 'end', -80), { start: 0, length: 1, offset: 0 });
	assert.deepEqual(trimmed(movie, 'start', 10), { start: 10, length: 40, offset: 10 });
	assert.deepEqual(trimmed(movie, 'start', -5), { start: 0, length: 50, offset: 0 }, 'not before the file’s start');
	assert.deepEqual(trimmed(red, 'start', -20), { start: 30, length: 45, offset: 0 }, 'a colour has no file');
	assert.deepEqual(trimmed(red, 'end', 100), { start: 50, length: 125, offset: 0 });
});

test('a move snaps to the nearest edge or playhead within reach', () => {
	const targets = snapTargets({ strips: [movie, sound, red], start: 0 }, new Set(['c']), 33);
	assert.deepEqual(targets.sort((a, b) => a - b), [0, 33, 50]);
	assert.equal(snapped(-15, [50, 75], targets, 3), -17, 'its start onto the playhead');
	assert.equal(snapped(-10, [50, 75], targets, 3), -10, 'nothing near');
	assert.equal(snapped(1, [50, 75], targets, 3), 0, 'back onto the movie’s end');
	assert.deepEqual(cuts([movie, red]), [0, 50, 75]);
});

test('two strips meeting in a channel take a cross-dissolve', () => {
	assert.deepEqual(meeting([movie, sound, red], new Set(['c', 'm']))?.map((s) => s.id), ['m', 'c']);
	assert.equal(meeting([movie, sound, red], new Set(['c', 's'])), null, 'not across sections');
});

test('the Preview draws the channels from V1 up, a dissolve’s strips both, and mixes the sound', () => {
	const above = strip('t', 'image', 2, 10, 20);
	const info = { strips: [movie, sound, red, above], transitions: [{ id: 'x', a: 'm', b: 'c', before: 5, after: 5, length: 10 }], frame_rate: 25 };
	const at = frameAt(info, 12);
	assert.deepEqual(at.pictures.map((p) => p.strip.id), ['m', 't']);
	assert.deepEqual(at.sounds.map((p) => [p.strip.id, p.weight]), [['s', 1]]);
	// Two frames past the cut: the movie held under the colour, fading in.
	const dissolve = frameAt(info, 52);
	assert.deepEqual(dissolve.pictures.map((p) => p.strip.id), ['m', 'c']);
	assert.equal(dissolve.pictures[1].weight, 0.75);
	assert.equal(dissolve.pictures[0].time, 52.5 / 25);
	const muted = frameAt({ ...info, strips: [movie, { ...sound, mute: true }] }, 0);
	assert.deepEqual(muted.sounds, []);
	assert.deepEqual(near(info, 40, 0, 6).map((s) => s.id), ['m', 's', 'c'], 'the colour’s dissolve starts at 45');
});

test('a strip’s time in its file, and a picture fitted', () => {
	assert.equal(fileTime({ ...movie, offset: 10 }, 0, 25), 10.5 / 25);
	assert.equal(fileTime(movie, 100, 25), 59.5 / 25, 'held on its last frame');
	assert.equal(fileTime(movie, -3, 25), 0.5 / 25, 'and its first');
	assert.deepEqual(fit(320, 240, 1920, 1080), { x: 240, y: 0, width: 1440, height: 1080 });
});

test('a clip’s In and Out are Add Strip’s Offset and Length in the sequence’s frames', () => {
	assert.deepEqual(trimFrames({}, 25), { offset: 0, length: 0 }, 'the whole file');
	assert.deepEqual(trimFrames({ from: 0.4, to: 0.8 }, 25), { offset: 10, length: 10 });
	assert.deepEqual(trimFrames({ from: 0.4, to: 0.8 }, 30), { offset: 12, length: 12 }, 'at another frame rate');
	assert.deepEqual(trimFrames({ from: 1 }, 24), { offset: 24, length: 0 }, 'to the file’s end');
	assert.deepEqual(trimFrames({ from: 0.5, to: 0.51 }, 24), { offset: 12, length: 1 }, 'a frame at least');
});

test('a sound’s peaks gathered into a column a pixel', () => {
	// Four hundredths: quiet, loud, quiet, half.
	const p = { per_second: 100, data: Int8Array.from([-10, 10, 7, -127, 127, 90, 0, 0, 0, -64, 63, 45]) };
	const one = columns(p, 0, 0.01, 4);
	assert.deepEqual([one[3], one[4]], [-1, 1]);
	assert.ok(Math.abs(one[11] - 45 / 127) < 1e-6);
	// Two hundredths a column: the lowest and highest of both, and their RMS together.
	const two = columns(p, 0, 0.02, 2);
	assert.deepEqual([two[0], two[1]], [-1, 1]);
	assert.ok(Math.abs(two[2] - Math.sqrt((49 + 8100) / 2) / 127) < 1e-6);
	// Past the sound's ends, nothing; zoomed in, a hundredth over several columns.
	const out = columns(p, -0.01, 0.01, 6);
	assert.ok(Number.isNaN(out[0]) && Number.isNaN(out[15]) && Math.abs(out[4] - 10 / 127) < 1e-6);
	assert.equal(columns(p, 0.01, 0.0025, 4)[1], 1);
});

test('a strip’s waveform is drawn only where it’s in view', () => {
	// 100 frames at 10 pixels a frame, 25 a second, 20 frames into its file, in a lane 300 wide.
	assert.deepEqual(waveSpan(50, 100, 20, 10, 25, 300), { left: 0, width: 250, from: 0.8, per: 1 / 250 });
	assert.deepEqual(waveSpan(-500, 100, 20, 10, 25, 300), { left: 500, width: 300, from: 2.8, per: 1 / 250 });
	assert.equal(waveSpan(400, 100, 0, 10, 25, 300), null);
	assert.equal(waveSpan(-1000, 100, 0, 10, 25, 300), null);
});

test('a recording’s peaks gathered as its samples come, in any batches', () => {
	// 1,000 samples a second, ten to a hundredth: a rising ramp, then silence.
	const samples = Float32Array.from({ length: 35 }, (_, i) => (i < 20 ? (i - 10) / 10 : 0));
	const whole = new Gathering(1000);
	whole.push(samples);
	const bits = new Gathering(1000);
	for (const [a, b] of [[0, 3], [3, 17], [17, 35]]) bits.push(samples.slice(a, b));
	assert.deepEqual([...bits.peaks.data], [...whole.peaks.data], 'the same, however it came');
	assert.equal(whole.seconds, 0.03, 'only whole hundredths; the rest waits for more');
	assert.deepEqual([...whole.peaks.data.slice(0, 2)], [-127, Math.round(-0.1 * 127)]);
	assert.deepEqual([...whole.peaks.data.slice(6)], [0, 0, 0]);
	// A long recording grows past where it started.
	const long = new Gathering(1000);
	long.push(new Float32Array(30000).fill(0.5));
	assert.equal(long.peaks.data.length, 9000);
	assert.ok(Math.abs(columns(long.peaks, 29.99, 0.01, 1)[1] - 64 / 127) < 1e-6);
});

test('a strip’s thumbnails are the frames in view, each at its left edge on a round step', () => {
	assert.deepEqual([0.4, 1, 3, 7, 10, 49, 120].map(roundStep), [1, 1, 2, 5, 10, 20, 100]);
	// 100 frames at 2 pixels a frame, each thumbnail 40 wide: five, 20 frames apart.
	assert.deepEqual(frameSlots(0, 100, 0, 2, 1000, 40).map((s) => [s.left, s.frame]), [[0, 0], [40, 20], [80, 40], [120, 60], [160, 80]]);
	// 13 frames into its file, each a step of 20 on from the first at or after it.
	assert.deepEqual(frameSlots(0, 100, 13, 2, 1000, 40).map((s) => s.frame), [20, 40, 60, 80, 100]);
	// Scrolled 90 pixels past its start in a lane 100 wide: only the third to the fifth.
	assert.deepEqual(frameSlots(-90, 100, 0, 2, 100, 40).map((s) => s.left), [80, 120, 160]);
	// Not in view, or too narrow to draw.
	assert.deepEqual(frameSlots(500, 100, 0, 2, 100, 40), []);
	assert.deepEqual(frameSlots(0, 100, 0, 2, 100, 0), []);
	// Zoomed in past a frame a thumbnail: the whole frames, one drawn twice.
	assert.deepEqual(frameSlots(0, 3, 0, 64, 1000, 40).map((s) => s.frame), [0, 1, 2, 2, 3]);
	assert.deepEqual([frameSize(40, 30), frameSize(100, 56), frameSize(300, 400), frameSize(900, 500)], [64, 128, 512, 512]);
});

test('a MIDI strip’s notes are bars at the Tempo, higher notes higher', () => {
	const note = (pitch: number, start: number, length: number): Note => ({ pitch, start, length, velocity: 100, channel: 1 });
	// At 120 a minute a beat is half a second; at 0.01 seconds a pixel, 50 pixels.
	const boxes = noteBoxes([note(60, 0, 1), note(64, 1, 2), note(72, 40, 1)], 0, 0.01, 200, 120, 120);
	assert.deepEqual(boxes.map((b) => [b.x, b.width]), [[0, 49], [50, 99]], 'the third is past the canvas');
	// 60 to 72 is 13 rows, the lowest at the bottom, the highest at the top.
	const row = 120 / 13;
	assert.ok(Math.abs(boxes[0].y - 12 * row) < 1e-9 && Math.abs(boxes[1].y - 8 * row) < 1e-9);
	// A few pitches are kept to twelve rows, in the middle.
	const one = noteBoxes([note(60, 0, 1)], 0, 0.01, 200, 120, 120)[0];
	assert.deepEqual([one.y, one.height], [55, 9]);
	// Scrolled a second in, the first beat is out of view.
	assert.deepEqual(noteBoxes([note(60, 0, 1), note(60, 2, 1)], 1, 0.01, 200, 120, 120).map((b) => b.x), [0]);
	assert.deepEqual(noteBoxes([], 0, 0.01, 200, 120, 120), []);
	assert.ok(isMidiPath('a/Song.MID') && isMidiPath('b.midi') && !isMidiPath('c.mp3'));
});

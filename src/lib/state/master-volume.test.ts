import { test } from 'node:test';
import assert from 'node:assert/strict';
import { heardAt, letGo, masterGain, onMasterGain, scaled, setMasterGain } from './master-volume.ts';

test('a source plays at its own volume times the master’s, within what an element takes', () => {
	assert.equal(scaled(1, 0.5), 0.5);
	assert.equal(scaled(0.5, 0.5), 0.25);
	assert.equal(scaled(2, 0.7), 1);
	assert.equal(scaled(1, 0), 0);
	assert.equal(scaled(-1, 1), 0);
});

test('elements heard follow the master as it changes, until they’re let go', () => {
	const a = { volume: 1 };
	const b = { volume: 1 };
	const told: number[] = [];
	const stop = onMasterGain((g) => told.push(g));
	setMasterGain(0.5);
	heardAt(a, 1);
	heardAt(b, 0.4);
	assert.equal(a.volume, 0.5);
	assert.equal(b.volume, 0.2);
	setMasterGain(0.25);
	assert.equal(a.volume, 0.25);
	assert.equal(b.volume, 0.1);
	letGo(b);
	heardAt(a, 0.8);
	setMasterGain(1);
	assert.equal(a.volume, 0.8);
	assert.equal(b.volume, 0.1);
	// The same again tells nobody; past the ends is kept within them.
	setMasterGain(1);
	setMasterGain(3);
	assert.equal(masterGain(), 1);
	stop();
	setMasterGain(0);
	assert.deepEqual(told, [0.5, 0.25, 1]);
	letGo(a);
	setMasterGain(1);
});

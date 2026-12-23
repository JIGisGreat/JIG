import assert from 'node:assert/strict';
import { test } from 'node:test';
import { LoopGuard, MOST_RUNS, WINDOW_MS } from './loop-guard.ts';

test('a placement run past the cap in a short while is stopped, and says so once', () => {
	const g = new LoopGuard();
	for (let i = 0; i < MOST_RUNS; i++) assert.equal(g.allow('a', i * 100), true);
	assert.equal(g.allow('a', 5000), 'stopped');
	assert.equal(g.allow('a', 5001), false);
	assert.equal(g.allow('a', 10 * WINDOW_MS), false, 'it stays stopped');
	assert.equal(g.allow('b', 5002), true, 'another placement is its own');
});

test('runs spread over time never reach the cap', () => {
	const g = new LoopGuard();
	for (let i = 0; i < 100; i++) assert.equal(g.allow('a', i * WINDOW_MS), true);
});

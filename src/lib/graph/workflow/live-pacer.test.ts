/* A node editor area's live runs as a value is dragged (./live-pacer.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { KEEP_UP_MS, LivePacer } from './live-pacer.ts';

/** Runs that end when told to, each taking `ms` on the pacer's clock. */
function fakeRuns(ms: number) {
	let clock = 0;
	const started: string[] = [];
	const ends = new Map<string, () => void>();
	let key = '';
	const pacer = new LivePacer(
		{
			start: async () => {
				const id = `${started.length}`;
				started.push(key);
				return id;
			},
			ended: (id) => new Promise<void>((resolve) => ends.set(id, () => { clock += ms; resolve(); }))
		},
		() => clock
	);
	const tick = () => new Promise((r) => setTimeout(r, 0));
	return {
		started,
		async request(k: string, dragging: boolean) { key = k; pacer.request(k, dragging); await tick(); },
		async end(id: number) { ends.get(`${id}`)!(); await tick(); await tick(); }
	};
}

test('a drag sends one run at a time, the newest value once the last ends', async () => {
	const r = fakeRuns(10);
	await r.request('a', true);
	await r.request('b', true);
	await r.request('c', true);
	assert.deepEqual(r.started, ['a']);
	await r.end(0);
	assert.deepEqual(r.started, ['a', 'c']);
	await r.end(1);
	// Let go on the value last sent: nothing more runs.
	await r.request('c', false);
	assert.deepEqual(r.started, ['a', 'c']);
});

test('letting go of a new value runs it at once', async () => {
	const r = fakeRuns(10);
	await r.request('a', true);
	await r.request('b', false);
	assert.deepEqual(r.started, ['a', 'b']);
});

test('runs slower than KEEP_UP_MS wait for the drag to be let go', async () => {
	const r = fakeRuns(KEEP_UP_MS + 1);
	await r.request('a', false);
	await r.end(0);
	await r.request('b', true);
	await r.request('c', true);
	assert.deepEqual(r.started, ['a']);
	await r.request('c', false);
	assert.deepEqual(r.started, ['a', 'c']);
});

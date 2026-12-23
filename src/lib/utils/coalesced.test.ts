/* A read asked for many times at once, made once and once more (./coalesced.ts), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { coalesced } from './coalesced.ts';

test('a thousand asks while a read runs make one more read, which starts after the last (8a14)', async () => {
	const started: number[] = [];
	let asks = 0;
	let finish = () => {};
	const read = coalesced(() => {
		started.push(asks);
		return new Promise<void>((r) => (finish = r));
	});
	const first = read();
	asks = 1;
	const later = Array.from({ length: 1000 }, () => read());
	assert.equal(started.length, 1);
	assert.ok(later.every((p) => p === later[0]), 'every ask meanwhile waits for the same read');
	finish();
	await first;
	await Promise.resolve();
	assert.equal(started.length, 2);
	assert.equal(started[1], 1, 'the second read starts after the asks');
	finish();
	await later[0];
});

test('a read that fails still lets the next one run', async () => {
	let n = 0;
	const read = coalesced(async () => {
		n++;
		if (n === 1) throw new Error('away');
	});
	const first = read();
	const second = read();
	await assert.rejects(first);
	await second;
	assert.equal(n, 2);
	await read();
	assert.equal(n, 3);
});

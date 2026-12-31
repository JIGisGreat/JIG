import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mapLimited } from './map-limited.ts';

test('runs a few at once and keeps the order', async () => {
	let running = 0;
	let most = 0;
	const out = await mapLimited([5, 1, 4, 2, 3], 2, async (n) => {
		most = Math.max(most, ++running);
		await new Promise((done) => setTimeout(done, n));
		running--;
		return n * 2;
	});
	assert.deepEqual(out, [10, 2, 8, 4, 6]);
	assert.equal(most, 2);
});

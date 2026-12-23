/* Info's Security source's list, what was read and what's come live merged
   (docs/architecture/safeguards/automated-attacks.md#the-security-log), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mergeSecurity } from './security-merge.ts';

const entry = (time: number, message: string, security = 'signed_in') => ({ time, level: 'info' as const, message, source: 'jig', security });

test('an entry read and heard live is shown once, the live ones after the read', () => {
	const read = [entry(1, 'a'), entry(2, 'b')];
	const live = [entry(2, 'b'), entry(3, 'c'), entry(3, 'c')];
	const merged = mergeSecurity(read, live);
	assert.deepEqual(merged.map((e) => e.message), ['a', 'b', 'c']);
	assert.equal(new Set(merged.map((e) => e.key)).size, 3);
});

test('two entries that say the same at different times are both kept', () => {
	const merged = mergeSecurity([entry(1, 'same')], [entry(5, 'same')]);
	assert.equal(merged.length, 2);
});

test('with nothing read, the live ones are all there is', () => {
	assert.deepEqual(mergeSecurity([], [entry(4, 'x')]).map((e) => e.message), ['x']);
	assert.deepEqual(mergeSecurity([], []), []);
});

/* A container's output given twice passed over, and only that (docs/editors/info.md#a-containers-output),
   run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { SeenLines, secondsOf } from './seen-lines.ts';

test('times read to the second and its fraction', () => {
	assert.equal(secondsOf('2026-11-27T10:00:01.500000000Z'), 1795773601.5);
});

test('a line stamped earlier on the other stream is new; one given again is not', () => {
	const seen = new SeenLines(30);
	assert.equal(seen.fresh('stdout', '2026-11-27T10:00:02.000000000Z', 'later'), true);
	assert.equal(seen.fresh('stderr', '2026-11-27T10:00:01.500000000Z', 'earlier'), true);
	assert.equal(seen.fresh('stdout', '2026-11-27T10:00:02.000000000Z', 'same time, other text'), true);
	assert.equal(seen.fresh('stdout', '2026-11-27T10:00:02.000000000Z', 'later'), false);
	assert.equal(seen.fresh('stderr', '2026-11-27T10:00:01.500000000Z', 'earlier'), false);
	// The same text on the other stream, at the same time, is another line.
	assert.equal(seen.fresh('stderr', '2026-11-27T10:00:02.000000000Z', 'later'), true);
	assert.equal(seen.fresh('stdout', '', 'no time'), true);
	assert.equal(seen.fresh('stdout', '', 'no time'), true);
});

test('lines are remembered only within the window, and at most so many', () => {
	const seen = new SeenLines(4, 3);
	seen.fresh('stdout', '2026-11-27T10:00:01.000000000Z', 'old');
	seen.fresh('stdout', '2026-11-27T10:00:07.000000000Z', 'new');
	assert.equal(seen.size, 1);
	for (let i = 0; i < 5; i++) seen.fresh('stdout', `2026-11-27T10:00:07.00000000${i}Z`, 'x');
	assert.equal(seen.size, 3);
});

/* An outline's tree (./outline.ts): levels by a stack, folds by key, the row standing for an
   entry folded away, and the entry being read; run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { entryAt, outlineKeys, outlineLevels, outlineRows, rowFor } from './outline.ts';

const E = (pairs: [number, string][]) => pairs.map(([depth, label]) => ({ depth, label }));

test('levels nest each entry under the shallower one before it, a jump one step in', () => {
	const entries = E([[1, 'A'], [3, 'B'], [2, 'C'], [2, 'D'], [1, 'E'], [4, 'F']]);
	const { level, under } = outlineLevels(entries);
	assert.deepEqual(level, [0, 1, 1, 1, 0, 1]);
	assert.deepEqual(under, [-1, 0, 0, 0, -1, 4]);
});

test('a deep outline is read without recursion', () => {
	const entries = Array.from({ length: 100_000 }, (_, i) => ({ depth: i + 1, label: `${i}` }));
	assert.equal(outlineLevels(entries).level[99_999], 99_999);
	assert.equal(outlineRows(entries, new Set()).length, 100_000);
});

test('folding hides what is under an entry, kept by its key as entries above change', () => {
	const entries = E([[1, 'A'], [2, 'B'], [3, 'C'], [2, 'D'], [1, 'E']]);
	const keys = outlineKeys(entries);
	const rows = outlineRows(entries, new Set([keys[1]]));
	assert.deepEqual(rows.map((r) => entries[r.index].label), ['A', 'B', 'D', 'E']);
	assert.equal(rows[1].parent, true);
	// A heading added above keeps B folded.
	const more = E([[1, 'New'], [1, 'A'], [2, 'B'], [3, 'C'], [2, 'D']]);
	assert.deepEqual(outlineRows(more, new Set([keys[1]])).map((r) => more[r.index].label), ['New', 'A', 'B', 'D']);
	// The same words twice are told apart.
	assert.notEqual(outlineKeys(E([[1, 'X'], [1, 'X']]))[0], outlineKeys(E([[1, 'X'], [1, 'X']]))[1]);
});

test('an entry folded away is stood for by the one it is under', () => {
	const entries = E([[1, 'A'], [2, 'B'], [3, 'C'], [1, 'D']]);
	const rows = outlineRows(entries, new Set([outlineKeys(entries)[0]]));
	const { under } = outlineLevels(entries);
	assert.equal(rowFor(rows, under, 2), 0);
	assert.equal(rowFor(rows, under, 3), 1);
	assert.equal(rowFor(rows, under, -1), -1);
});

test('the entry being read is the last at or before the place', () => {
	assert.equal(entryAt([3, 10, 20], 0), -1);
	assert.equal(entryAt([3, 10, 20], 3), 0);
	assert.equal(entryAt([3, 10, 20], 15), 1);
	assert.equal(entryAt([3, 10, 20], 99), 2);
});

test('an entry given a key is folded by it', () => {
	const entries = [{ depth: 1, label: 'Group', key: 'g' }, { depth: 2, label: 'Page' }];
	assert.equal(outlineKeys(entries)[0], 'g');
	assert.deepEqual(outlineRows(entries, new Set(['g'])).map((r) => r.index), [0]);
});

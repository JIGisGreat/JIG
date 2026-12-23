/* Finding words in a PDF's pages (./pdf-find.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { findIn, pieces, query } from './pdf-find.ts';

test('a query is folded, its spaces one each and none at the ends', () => {
	assert.equal(query('  Quick\t  BROWN '), 'quick brown');
	assert.equal(query(''), '');
});

test('a match is found within an item, ignoring case', () => {
	const items = [{ str: 'The Quick fox' }];
	assert.deepEqual(findIn(items, query('quick')), [{ start: [0, 4], end: [0, 9] }]);
});

test('a match runs across items and a line end, any spaces matching any', () => {
	const items = [{ str: 'quick  ' }, { str: 'brown', hasEOL: true }, { str: 'fox jumps' }];
	assert.deepEqual(findIn(items, query('quick brown fox')), [{ start: [0, 0], end: [2, 3] }]);
});

test('matches are every one in order, none overlapping', () => {
	const items = [{ str: 'aaaa' }];
	assert.deepEqual(findIn(items, 'aa'), [
		{ start: [0, 0], end: [0, 2] },
		{ start: [0, 2], end: [0, 4] }
	]);
	assert.deepEqual(findIn(items, ''), []);
	assert.deepEqual(findIn(items, 'b'), []);
});

test('a letter whose lower case is longer is kept, so places stay true', () => {
	const items = [{ str: 'İstanbul' }];
	assert.deepEqual(findIn(items, query('stanbul')), [{ start: [0, 1], end: [0, 8] }]);
});

test('each item a match covers is cut into the pieces to mark', () => {
	const items = [{ str: 'quick ' }, { str: 'brown', hasEOL: true }, { str: 'fox' }];
	const matches = findIn(items, query('ck brown f'));
	const cut = pieces(matches, items);
	assert.deepEqual([...cut.entries()], [
		[0, [[3, 6, 0]]],
		[1, [[0, 5, 0]]],
		[2, [[0, 1, 0]]]
	]);
});

test('letters past ASCII are folded and any space matches, a no-break one too', () => {
	const items = [{ str: 'ÇA  va' }, { str: '\tÉTÉ', hasEOL: true }, { str: 'next' }];
	assert.deepEqual(findIn(items, query('ça va été next')), [{ start: [0, 0], end: [2, 4] }]);
});

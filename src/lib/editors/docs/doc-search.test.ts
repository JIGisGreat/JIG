/* The Docs editor's search results' words (docs/editors/docs.md#search-in-the-window), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { plainWords, snippet } from './doc-search.ts';

test("Markdown is shown as a reader sees it", () => {
	const md = '- **Links** go [to a page](https://example.com/y), `code` stays.\n\n| A | B |\n|---|---|\n| one | two |\n\n```md\n## x\n```';
	assert.equal(plainWords(md), 'Links go to a page, code stays. A B one two x');
	assert.equal(plainWords('`doc_page` and `doc_chunk` records, _really_'), 'doc_page and doc_chunk records, really');
});

test('a short section is shown whole', () => {
	assert.equal(snippet('Groups of saved workflows.', 'saved'), 'Groups of saved workflows.');
});

test('a long one from a little before the first word found, cut at a word', () => {
	const text = `${'filler '.repeat(60)}the linked workflows are here ${'after '.repeat(60)}`;
	const got = snippet(text, 'LINKED', 80);
	assert.ok(got.startsWith('…filler') && got.endsWith('…'), got);
	assert.ok(got.includes('linked workflows'), got);
	assert.ok(got.length <= 82, got);
	// None found: from the start.
	assert.ok(snippet(text, 'nowhere', 80).startsWith('filler'));
});

test('near the end, as much before it as fits', () => {
	const text = `${'filler '.repeat(60)}the end`;
	const got = snippet(text, 'end', 80);
	assert.ok(got.startsWith('…') && got.endsWith('the end') && !got.endsWith('…'), got);
});

test('it centres on the first word that says something, not on a stop word', () => {
	const text = `the ${'filler '.repeat(60)}linked workflows are here ${'after '.repeat(60)}`;
	const got = snippet(text, 'the linked', 80);
	assert.ok(got.startsWith('…filler') && got.includes('linked workflows'), got);
	// A query of nothing else still finds its word.
	assert.ok(snippet(text, 'the', 80).startsWith('the filler'));
});

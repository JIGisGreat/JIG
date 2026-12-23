/* Bidirectional controls shown, not obeyed (docs/ai/tools/approving.md), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bidiParts, markBidiHtml } from './bidi.ts';

test('text without controls is one plain piece', () => {
	assert.deepEqual(bidiParts('notes.txt'), ['notes.txt']);
});

test('a right-to-left override is its code, in place, so the name reads as stored', () => {
	assert.deepEqual(bidiParts('aaaa\u202Etxt.exe'), ['aaaa', { code: 'U+202E' }, 'txt.exe']);
	assert.deepEqual(bidiParts('\u2066x\u2069'), [{ code: 'U+2066' }, 'x', { code: 'U+2069' }]);
});

test('in HTML, only text is marked, never a tag or its attributes', () => {
	const html = '<a href="https://x.ca/\u202E">invoice\u202Egnp.exe</a>';
	const got = markBidiHtml(html, (code) => `Control character ${code}`);
	assert.equal(
		got,
		'<a href="https://x.ca/\u202E">invoice<span class="bidi-mark" role="img" aria-label="Control character U+202E" data-tooltip="Control character U+202E">•</span>gnp.exe</a>'
	);
	assert.equal(markBidiHtml('<p>plain</p>', () => 'x'), '<p>plain</p>');
});

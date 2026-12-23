/* What's read aloud of a reply (docs/editors/chat/composer.md#reading-aloud): Markdown as words
   said, and cut into pieces, run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { spokenPieces, spokenText } from './spoken-text.ts';

test("Markdown is read as what's said, without its marks", () => {
	const reply = [
		'## Your options',
		'',
		'Here is **the plan**, from [the docs](https://example.com/x) and `npm run check`:',
		'it takes *two* steps.',
		'',
		'- First, build_it',
		'- Second: ~~ship~~ test it!',
		'1. One',
		'> Quoted words',
		'',
		'```python',
		'print("never read")',
		'```',
		'',
		'| Name | Size |',
		'|------|-----:|',
		'| a.txt | 3 KB |',
		'',
		'---',
		'![a chart](chart.png) See <https://example.com> or https://example.com/y for <b>more</b>.'
	].join('\n');
	assert.equal(
		spokenText(reply),
		[
			'Your options.',
			'Here is the plan, from the docs and npm run check: it takes two steps.',
			'First, build_it.',
			'Second: ship test it!',
			'One.',
			'Quoted words',
			'Name, Size.',
			'a.txt, 3 KB.',
			'See or for more.'
		].join('\n\n')
	);
	assert.equal(spokenText('~~~\ncode\n```\nstill code\n~~~\nAfter.'), 'After.');
	assert.equal(spokenText(''), '');
});

test('the first piece is short, so the voice starts soon, and a paragraph ends a piece', () => {
	const text = 'One sentence here. Two sentences here. Three sentences here.\n\nA new paragraph.';
	assert.deepEqual(spokenPieces(text, 40, 200), [
		'One sentence here. Two sentences here.',
		'Three sentences here.',
		'A new paragraph.'
	]);
	// A first sentence longer than the first piece is that piece alone.
	assert.deepEqual(spokenPieces('A rather long first sentence indeed. Short.', 10, 200), ['A rather long first sentence indeed.', 'Short.']);
	assert.deepEqual(spokenPieces('  \n\n '), []);
});

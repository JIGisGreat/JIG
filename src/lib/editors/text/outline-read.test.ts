/* A text's outline (./outline-read.ts): Markdown's headings, past code and front matter, and a
   Fountain script's sections and scenes; run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fountainOutline, markdownOutline, matchDrawn, plainHeading } from './outline-read.ts';

test("Markdown's headings, nested by level, on their lines", () => {
	const text = ['---', 'title: x', '---', '# One', 'text', '', '## Two ##', '```', '# not', '```', 'Three', '=====', '', 'Four', 'more', '---', '', '- item', '---', '    # code', '#nospace', '### **Five** [link](x) `c`'].join('\n');
	assert.deepEqual(markdownOutline(text), [
		{ label: 'One', depth: 1, line: 3 },
		{ label: 'Two', depth: 2, line: 6 },
		{ label: 'Three', depth: 1, line: 10 },
		{ label: 'Four more', depth: 2, line: 13 },
		{ label: 'Five link c', depth: 3, line: 21 }
	]);
});

test('a heading keeps underscores inside words and escaped marks', () => {
	assert.equal(plainHeading('snake_case and _it_ \\# here'), 'snake_case and it # here');
});

test("a Fountain script's sections, and scenes under the section before them", () => {
	const text = ['Title: X', '', '# Act One', '', 'INT. HOUSE - DAY #1#', '', 'Action.', '', '## Part', '', '.FLASHBACK', '', 'EXT. ROAD - NIGHT'].join('\n');
	assert.deepEqual(fountainOutline(text), [
		{ label: 'Act One', depth: 1, line: 2 },
		{ label: '1 INT. HOUSE - DAY', depth: 2, line: 4 },
		{ label: 'Part', depth: 2, line: 8 },
		{ label: 'FLASHBACK', depth: 3, line: 10 },
		{ label: 'EXT. ROAD - NIGHT', depth: 3, line: 12 }
	]);
});

test('headings matched with those drawn by their words, skipping extra ones', () => {
	const headings = [{ label: 'One', depth: 1 }, { label: 'Gone', depth: 1 }, { label: 'Two', depth: 2 }];
	assert.deepEqual(matchDrawn(headings, ['title: x', 'One', 'Two']), [1, -1, 2]);
});

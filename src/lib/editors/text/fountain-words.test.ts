/* What Tab completes in a script (./fountain-words.ts), and scenes numbered as the engine
   numbers them (./fountain.ts' `sceneNumbers`, the cases `engine/tests/test_fountain.py` reads
   too); run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { sceneNumbers } from './fountain.ts';
import { nameOf, offerAt, PREFIXES, scriptWords, TIMES } from './fountain-words.ts';
import { fountainOutline } from './outline-read.ts';

interface Cases {
	numbers: { name: string; written: string[]; numbers: string[] }[];
}

const CASES: Cases = JSON.parse(readFileSync(new URL('./fountain-cases.json', import.meta.url), 'utf8'));

for (const c of CASES.numbers) {
	test(`numbers: ${c.name}`, () => {
		assert.deepEqual(sceneNumbers(c.written), c.numbers);
	});
}

test('the outline numbers every scene when asked, keeping a written number', () => {
	const text = 'INT. A - DAY\n\nOne.\n\nEXT. B - NIGHT #4#\n\nTwo.\n\n.C\n\nThree.\n';
	assert.deepEqual(fountainOutline(text).map((e) => e.label), ['INT. A - DAY', '4 EXT. B - NIGHT', 'C']);
	assert.deepEqual(fountainOutline(text, true).map((e) => e.label), ['1 INT. A - DAY', '4 EXT. B - NIGHT', '5 C']);
});

const SCRIPT = [
	'INT. HOUSE - DAY',
	'',
	'BOB',
	'Hi.',
	'',
	'ALICE (V.O.)',
	'Hello.',
	'',
	'EXT. YARD - NIGHT #2#',
	'',
	'@McCLANE',
	'Yippee.',
	'',
	'BOB',
	'Again.',
	'',
	'.HOUSE - CONTINUOUS',
	'',
	'ALICE ^',
	'Both.',
	'',
	'INT. HOUSE - DAY',
	''
].join('\n');

test('names and heading parts ranked by use, then by the last used', () => {
	const w = scriptWords(SCRIPT);
	// BOB and ALICE twice each, ALICE used last; McCLANE once.
	assert.deepEqual(w.names, ['ALICE', 'BOB', 'McCLANE']);
	assert.deepEqual(w.locations, ['HOUSE', 'YARD']);
	assert.deepEqual(w.times, ['DAY', 'CONTINUOUS', 'NIGHT', ...TIMES.filter((t) => !['DAY', 'CONTINUOUS', 'NIGHT'].includes(t))]);
	assert.deepEqual(w.prefixes, ['INT.', 'EXT.', ...PREFIXES.slice(2)]);
	assert.equal(nameOf('@Bob (O.S.) ^'), 'Bob');
});

test('a cue offers names after a blank line, in capitals or forced', () => {
	const w = scriptWords(SCRIPT);
	assert.deepEqual(offerAt(w, 'B', '', true), { from: 0, words: ['BOB'] });
	assert.deepEqual(offerAt(w, 'A', '', true), { from: 0, words: ['ALICE'] });
	assert.equal(offerAt(w, 'B', '', false), null, 'not after a line that isn’t blank');
	assert.equal(offerAt(w, 'Bo', '', true), null, 'not in action');
	assert.equal(offerAt(w, 'BOB', '', true), null, 'not once it’s typed whole');
	assert.equal(offerAt(w, 'B', 'x', true), null, 'not before more of the line');
	assert.deepEqual(offerAt(w, '@mc', '', true), { from: 1, words: ['McCLANE'] });
	assert.equal(offerAt(w, 'BOB (', '', true), null, 'not in an extension');
});

test('a heading offers its prefix, then its location, then its time', () => {
	const w = scriptWords(SCRIPT);
	assert.deepEqual(offerAt(w, 'INT', '', true), { from: 0, words: ['INT.', 'INT./EXT.'], then: ' ' });
	assert.deepEqual(offerAt(w, 'INT. H', '', false), { from: 5, words: ['HOUSE'] });
	assert.deepEqual(offerAt(w, 'int. ', '', true)?.words, ['HOUSE', 'YARD']);
	assert.deepEqual(offerAt(w, 'EXT. YARD - N', '', true), { from: 12, words: ['NIGHT'] });
	assert.deepEqual(offerAt(w, '.H', '', true), { from: 1, words: ['HOUSE'] });
	assert.equal(offerAt(w, '...', '', true), null, 'an ellipsis isn’t a heading');
	assert.equal(offerAt(w, 'EXT. YARD -', '', true), null);
});

test('a name that starts like a prefix is still a name', () => {
	const w = scriptWords('INTERN\nHi.\n\n');
	assert.deepEqual(offerAt(w, 'INT', '', true), { from: 0, words: ['INT.', 'INT./EXT.'], then: ' ' });
	assert.deepEqual(offerAt(w, 'INTE', '', true), { from: 0, words: ['INTERN'] });
});

test('a long script’s words are read quickly', () => {
	const scene = (i: number) => `INT. ROOM ${i % 40} - DAY\n\nSomething happens here, at length.\n\nNAME ${i % 25}\nA line of dialogue.\n\nNAME ${(i + 1) % 25}\nAnother.\n\n`;
	const text = Array.from({ length: 600 }, (_, i) => scene(i)).join('');
	const start = performance.now();
	const w = scriptWords(text);
	const took = performance.now() - start;
	assert.equal(w.names.length, 25);
	assert.ok(took < 100, `${took} ms`);
});

/* A screenplay's lines read as the engine reads them (./fountain.ts), the cases
   `engine/tests/test_fountain.py` reads too; run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { boneyardOf, emphasis, read, stretch } from './fountain.ts';
import { partsOf, placed } from './fountain-parts.ts';

interface Cases {
	lines: { name: string; text: string[]; kinds: string[] }[];
	emphasis: { name: string; text: string; spans: [string, string][] }[];
}

const CASES: Cases = JSON.parse(readFileSync(new URL('./fountain-cases.json', import.meta.url), 'utf8'));

for (const c of CASES.lines) {
	test(`lines: ${c.name}`, () => {
		assert.deepEqual(read(c.text.join('\n')).map((l) => l.kind), c.kinds);
	});
}

for (const c of CASES.emphasis) {
	test(`emphasis: ${c.name}`, () => {
		assert.deepEqual(emphasis(c.text).spans, c.spans);
	});
}

test('emphasis says where its styles and marks are', () => {
	const e = emphasis('a **b *c* d** \\*e');
	assert.deepEqual(e.styled, [[4, 6, 'b'], [7, 8, 'bi'], [9, 11, 'b']]);
	assert.deepEqual(e.marks, [[2, 4], [6, 7], [8, 9], [11, 13], [14, 15]]);
});

test('what is hidden is placed in its lines, and a line of nothing else dropped', () => {
	const lines = read('BOB\n[[louder]]\nHi [[there]] you.\n\n/*\n\ngone */ Kept.');
	assert.deepEqual(lines.map((l) => l.kind), ['character', 'note', 'dialogue', 'blank', 'boneyard', 'boneyard', 'action']);
	assert.deepEqual(lines[2].hidden, [[3, 12, 'note']]);
	assert.equal(lines[2].seen, 'Hi  you.');
	assert.deepEqual(lines[6].hidden, [[0, 7, 'boneyard']]);
	assert.equal(lines[6].at[0], 7);
});

test('a line\'s marks, extension and number are found, emphasis\'s in groups', () => {
	const [heading, , name, said, , end] = read('.INT. HOUSE #1A#\n\n@McCLANE (V.O.) ^\nIt\'s **so** *very* [[x]] _me_.\n\n> THE END <').map(partsOf);
	assert.deepEqual(heading.lead, [0, 1]);
	assert.deepEqual(heading.number, [12, 16]);
	assert.deepEqual([name.lead, name.extension, name.tail], [[0, 1], [9, 15], [16, 17]]);
	assert.deepEqual(said.groups.map((g) => g.around), [[5, 11], [12, 18], [20, 24]]);
	assert.deepEqual(said.groups[0].marks, [[5, 7], [9, 11]]);
	assert.deepEqual([end.lead, end.tail], [[0, 1], [10, 11]]);
	// Placed past the note taken out of what's seen.
	const line = read('Hi [[there]] _you_.')[0];
	assert.deepEqual(placed(line, 100, partsOf(line).groups[0].around), [113, 118]);
});

/** Each line read only within its stretch, as the editor reads what's in view. */
function inStretches(text: string): string[] {
	const lines = text.split('\n');
	const starts: number[] = [];
	lines.reduce((at, l) => (starts.push(at), at + l.length + 1), 0);
	const bones = boneyardOf(text);
	const buried = (n: number) => bones.some(([a, b]) => a < starts[n] && starts[n] < b);
	return lines.map((_, n) => {
		const [a, b] = stretch((k) => lines[k], lines.length, n, n, buried);
		const from = starts[a];
		const to = starts[b] + lines[b].length;
		const inside = bones.filter(([x, y]) => y > from && x < to).map(([x, y]): [number, number] => [Math.max(x, from) - from, Math.min(y, to) - from]);
		return read(text.slice(from, to), a === 0, inside)[n - a].kind;
	});
}

test('a stretch around a line reads it as the whole text does', () => {
	for (const c of CASES.lines) assert.deepEqual(inStretches(c.text.join('\n')), c.kinds, c.name);
	const text = 'Title: X\n\n/*\nINT. A - DAY\n\nBOB\n*/\n\nBOB\n[[a\n  \nb]]\nHi.\n\n> END <';
	assert.deepEqual(inStretches(text), read(text).map((l) => l.kind));
});

test('a long script is read quickly', () => {
	const scene = 'INT. HOUSE - DAY\n\nBrick *walks* in [[a note]].\n\nBRICK\nWhere is **everyone**?\n(beat)\nHello?\n\n';
	const text = scene.repeat(3000);
	const start = performance.now();
	const lines = read(text);
	const took = performance.now() - start;
	assert.equal(lines[4].kind, 'character');
	assert.ok(took < 500, `${took} ms`);
});

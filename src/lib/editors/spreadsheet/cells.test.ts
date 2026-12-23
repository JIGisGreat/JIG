/* The Spreadsheet editor's cells, rows, columns and looks (docs/editors/spreadsheet.md), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cellName, columnName, formulaSafe, MOST_COLUMNS, MOST_ROWS, parseCell, parseText, typed } from './cells.ts';
import { columnAt, columnLines, RowLines } from './sheet-lines.ts';
import { lookStyle, type Look } from './sheet-looks.ts';

test('columns are lettered as a spreadsheet letters them', () => {
	assert.equal(columnName(0), 'A');
	assert.equal(columnName(25), 'Z');
	assert.equal(columnName(26), 'AA');
	assert.equal(columnName(701), 'ZZ');
	assert.equal(columnName(702), 'AAA');
	assert.equal(columnName(MOST_COLUMNS - 1), 'XFD');
	assert.equal(cellName(3, 3), 'D4');
});

test('a cell is found by its name, in either case and with $', () => {
	assert.deepEqual(parseCell('b12'), [11, 1]);
	assert.deepEqual(parseCell(' $B$12 '), [11, 1]);
	assert.deepEqual(parseCell('XFD1048576'), [MOST_ROWS - 1, MOST_COLUMNS - 1]);
	for (let c = 0; c < 800; c += 37) assert.deepEqual(parseCell(cellName(5, c)), [5, c]);
	// Past the sheet's edges, or not a cell.
	for (const text of ['XFE1', 'A0', 'A1048577', 'AAAA1', 'A', '12', 'A1:B2', 'Sheet1!A1', '']) assert.equal(parseCell(text), null, text);
});

test('what is typed is read as Calc reads it', () => {
	assert.deepEqual(typed(''), { value: null, formula: false });
	assert.deepEqual(typed('=SUM(B2:B9)'), { value: '=SUM(B2:B9)', formula: true });
	assert.deepEqual(typed('='), { value: '=', formula: false });
	assert.deepEqual(typed("'=1+1"), { value: '=1+1', formula: false });
	assert.deepEqual(typed("'12"), { value: '12', formula: false });
	assert.deepEqual(typed('TRUE'), { value: true, formula: false });
	assert.deepEqual(typed('false'), { value: false, formula: false });
	for (const [text, n] of [['1.5', 1.5], ['-2', -2], ['+3', 3], ['1e3', 1000], ['.5', 0.5], ['7.', 7], [' 4 ', 4]] as const) assert.deepEqual(typed(text), { value: n, formula: false }, text);
	// Text: dates are the engine's to read, and what only looks like a number stays text.
	for (const text of ['2026-11-15', '1,5', '50%', '1e', '0x10', 'Infinity', 'Pen']) assert.deepEqual(typed(text), { value: text, formula: false }, text);
});

test('pasted text is rows of cells, tabs between them, quotes taken off', () => {
	assert.deepEqual(parseText(''), []);
	assert.deepEqual(parseText('\n'), []);
	assert.deepEqual(parseText('a\tb\nc\td\n'), [['a', 'b'], ['c', 'd']]);
	assert.deepEqual(parseText('a\r\nb\rc'), [['a'], ['b'], ['c']]);
	assert.deepEqual(parseText('a\t\tb'), [['a', '', 'b']]);
	assert.deepEqual(parseText('"two\nlines"\t"say ""hi"""'), [['two\nlines', 'say "hi"']]);
	// A quote inside a cell is kept as it is.
	assert.deepEqual(parseText('5" pipe\tx'), [['5" pipe', 'x']]);
});

test('rows are as tall as the file has them, found by their place', () => {
	const rows = new RowLines(20, [[2, 3, 40], [5, 5, 0]]);
	assert.deepEqual([0, 1, 2, 3, 4, 5, 6].map((r) => rows.y(r)), [0, 20, 40, 80, 120, 140, 140]);
	assert.deepEqual([0, 2, 5, 6].map((r) => rows.h(r)), [20, 40, 0, 20]);
	assert.deepEqual([0, 19, 20, 40, 79, 80, 120, 139, 140, 160].map((y) => rows.at(y)), [0, 0, 1, 2, 2, 3, 4, 4, 6, 7]);
	const scaled = new RowLines(20, [[0, 0, 30]], 2);
	assert.equal(scaled.y(1), 60);
	assert.equal(scaled.at(MOST_ROWS * 40), MOST_ROWS - 1);
});

test('columns are as wide as the file has them', () => {
	const columns = columnLines(64, [[1, 1, 100], [2, 2, 0]], 1, 4, 0);
	assert.deepEqual([...columns.lefts.slice(0, 5)], [0, 64, 164, 164, 228]);
	assert.equal(columnAt(columns, 63), 0);
	assert.equal(columnAt(columns, 164), 3);
});

test("a cell's look is drawn as CSS, made once", () => {
	const look: Look = { bold: true, underline: true, strike: true, size: 1.5, font: 'Arial', fill: '#ffff00', colour: '#000000', valign: 'start', wrap: true };
	const css = lookStyle(look);
	assert.match(css, /font-weight: bold/);
	assert.match(css, /text-decoration-line: underline line-through/);
	assert.match(css, /font-size: 1.5em/);
	assert.match(css, /font-family: "Arial", var\(--font-family-body\)/);
	assert.match(css, /background: #ffff00/);
	assert.match(css, /justify-content: flex-start/);
	assert.equal(lookStyle(look), css);
	assert.equal(lookStyle(undefined), '');
	// Only a colour is taken as one, so a file can't add CSS to a cell.
	assert.equal(lookStyle({ colour: 'red; background-image: url(x)', fill: '#fff; outline: 0' }), '');
});

test('text copied out that starts as a formula would gets a \' first, as CSV is written', () => {
	assert.equal(formulaSafe('=HYPERLINK("https://x","y")'), `'=HYPERLINK("https://x","y")`);
	assert.equal(formulaSafe('@SUM(1)'), "'@SUM(1)");
	assert.equal(formulaSafe('+1+1'), "'+1+1");
	assert.equal(formulaSafe('-1+1'), "'-1+1");
	assert.equal(formulaSafe('\tx'), "'\tx");
	assert.equal(formulaSafe('-5'), '-5');
	assert.equal(formulaSafe('+1.5e3'), '+1.5e3');
	assert.equal(formulaSafe('plain'), 'plain');
	assert.equal(typed(formulaSafe('=1+1')).value, '=1+1');
});

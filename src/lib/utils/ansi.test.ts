/* ANSI escapes read for showing outside a terminal (docs/editors/info.md#a-containers-output),
   run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ANSI_COLOURS, readAnsi } from './ansi.ts';

const E = '\x1b';

test('a line without escapes is given back as it is, with no runs', () => {
	assert.deepEqual(readAnsi('listening on :80\twith a tab'), { text: 'listening on :80\twith a tab', spans: null });
});

test('Portainer’s line: its colours as runs, the plain text kept for search and copying', () => {
	const got = readAnsi(`${E}[90m2026/11/24 11:44AM${E}[0m ${E}[32mINF${E}[0m ${E}[1mstarting${E}[0m ${E}[36mbuild=${E}[0m251`);
	assert.equal(got.text, '2026/11/24 11:44AM INF starting build=251');
	assert.deepEqual(got.spans, [
		{ text: '2026/11/24 11:44AM', colour: ANSI_COLOURS[8] },
		{ text: ' ' },
		{ text: 'INF', colour: 'var(--colour-feedback-success)' },
		{ text: ' ' },
		{ text: 'starting', bold: true },
		{ text: ' ' },
		{ text: 'build=', colour: 'var(--colour-primary)' },
		{ text: '251' }
	]);
});

test('every other sequence and control character is dropped', () => {
	const got = readAnsi(`${E}]0;a title${E}\\${E}[2K${E}[1A${E}(Bdone${E}]8;;https://x.ca${E}\\link${E}]8;;${E}\\ \x07ok\r`);
	assert.deepEqual(got, { text: 'donelink ok', spans: null });
	// An unended OSC runs to the line's end; a lone ESC goes.
	assert.equal(readAnsi(`a${E}]0;title`).text, 'a');
	assert.equal(readAnsi(`a${E}`).text, 'a');
});

test('256 colours and true colour, in both forms, and attributes turned off', () => {
	assert.deepEqual(readAnsi(`${E}[38;5;196mred${E}[39m`).spans, [{ text: 'red', colour: 'rgb(255, 0, 0)' }]);
	assert.deepEqual(readAnsi(`${E}[38;5;3mok`).spans, [{ text: 'ok', colour: ANSI_COLOURS[3] }]);
	assert.deepEqual(readAnsi(`${E}[38;5;244mgrey`).spans, [{ text: 'grey', colour: 'rgb(128, 128, 128)' }]);
	assert.deepEqual(readAnsi(`${E}[1;38;2;10;20;30mrgb${E}[22m plain`).spans, [{ text: 'rgb', bold: true, colour: 'rgb(10, 20, 30)' }, { text: ' plain', colour: 'rgb(10, 20, 30)' }]);
	assert.deepEqual(readAnsi(`${E}[38:2::1:2:3mx`).spans, [{ text: 'x', colour: 'rgb(1, 2, 3)' }]);
	// A background is read past: what follows it isn't taken for a colour.
	assert.deepEqual(readAnsi(`${E}[48;5;1;3mx${E}[23my`).spans, [{ text: 'x', italic: true }, { text: 'y' }]);
	assert.deepEqual(readAnsi(`${E}[93;4mx${E}[mY`).spans, [{ text: 'x', colour: ANSI_COLOURS[11], underline: true }, { text: 'Y' }]);
});

test('styles only reset leave no runs', () => {
	assert.deepEqual(readAnsi(`${E}[0mplain${E}[0m`), { text: 'plain', spans: null });
});

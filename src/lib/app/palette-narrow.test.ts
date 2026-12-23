/* Narrowing the command palette with a word and a colon
   (docs/editors/window/commands.md#command-palette), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { COMMANDS, narrowed } from './palette-narrow.ts';

const words = new Map([
	['agent', 'agent'],
	['agents', 'agent'],
	['task list', 'task_list'],
	['commands', COMMANDS]
]);

test('a kind and a colon search that kind alone, for the rest', () => {
	assert.deepEqual(narrowed('agent: garden', words), { query: 'garden', commands: false, kind: 'agent', made: true });
	assert.deepEqual(narrowed(' Agents:', words), { query: '', commands: false, kind: 'agent', made: true });
	assert.deepEqual(narrowed('Task  List:inbox', words), { query: 'inbox', commands: false, kind: 'task_list', made: true });
});

test("the commands' word searches the menus alone", () => {
	assert.deepEqual(narrowed('commands: undo', words), { query: 'undo', commands: true, kind: null, made: false });
});

test('without a word it names, everything is searched for all of it', () => {
	assert.deepEqual(narrowed('garden', words), { query: 'garden', commands: true, kind: null, made: true });
	assert.deepEqual(narrowed('meeting: 3 pm', words), { query: 'meeting: 3 pm', commands: true, kind: null, made: true });
	assert.deepEqual(narrowed('', words), { query: '', commands: true, kind: null, made: true });
});

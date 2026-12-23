/* What an area widget takes and gives (docs/editors/dashboard/apps.md), set
   into and read from its editor's state, run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { EDITOR_SOCKETS, opensContent, readOutput, setInput } from './editor-sockets.ts';
import type { EditorType, Space } from './layout.svelte.ts';

test('a File Browser shown a folder goes there as Go does, and gives it and the file selected', () => {
	const spaces: Partial<Record<EditorType, Space>> = {
		files: { path: '/files', back: [], forward: ['/x'], selected: ['/files/a.txt'] }
	};
	assert.equal(readOutput(spaces, 'files', 'file'), '/files/a.txt');
	assert.ok(setInput(spaces, 'files', 'folder', '/files/photos'));
	assert.deepEqual(spaces.files, { path: '/files/photos', back: ['/files'], forward: [], selected: [] });
	assert.equal(readOutput(spaces, 'files', 'folder'), '/files/photos');
	assert.equal(readOutput(spaces, 'files', 'file'), null);
	// The same folder, or none, changes nothing.
	setInput(spaces, 'files', 'folder', '/files/photos');
	setInput(spaces, 'files', 'folder', '');
	assert.deepEqual(spaces.files!.back, ['/files']);
});

test('an editor not shown yet is given its state, which it fills in when shown', () => {
	const spaces: Partial<Record<EditorType, Space>> = {};
	setInput(spaces, 'tasks', 'search', 'garden');
	setInput(spaces, 'chat', 'message', 'Hello');
	setInput(spaces, 'chat', 'agent', 'agent:helper');
	assert.deepEqual(spaces, { tasks: { filter: { query: 'garden' } }, chat: { draft: 'Hello', agent: 'agent:helper' } });
	assert.equal(readOutput(spaces, 'tasks', 'task'), null);
	assert.equal(readOutput(spaces, 'files', 'folder'), null);
});

test('Tasks keeps the rest of its filter when its search or tag is set', () => {
	const filter = { status: 'open', assignee: 'user', due: 'any', tag: '', query: '' };
	const spaces: Partial<Record<EditorType, Space>> = { tasks: { list: 'inbox', selected: 't1', filter } };
	setInput(spaces, 'tasks', 'tag', 'home');
	setInput(spaces, 'tasks', 'list', 'work');
	assert.deepEqual(spaces.tasks!.filter, { ...filter, tag: 'home' });
	assert.equal(spaces.tasks!.list, 'work');
	assert.equal(readOutput(spaces, 'tasks', 'task'), 't1');
});

test('what a type has no socket for is refused, and ids are unique on each side', () => {
	const spaces: Partial<Record<EditorType, Space>> = {};
	assert.equal(setInput(spaces, 'files', 'file', 'x'), false);
	assert.equal(setInput(spaces, 'info', 'anything', 'x'), false);
	assert.deepEqual(spaces, {});
	for (const d of Object.values(EDITOR_SOCKETS)) {
		for (const side of [d.inputs, d.outputs, d.actions]) assert.equal(new Set(side.map((x) => x.id)).size, side.length);
	}
});

test('a File Browser shown a file goes to its folder and selects it', () => {
	const spaces: Partial<Record<EditorType, Space>> = { files: { path: '/files', back: [], forward: [], selected: [] } };
	assert.ok(setInput(spaces, 'files', 'show_file', '/files/out/report.pdf'));
	assert.deepEqual(spaces.files, { path: '/files/out', back: ['/files'], forward: [], selected: ['/files/out/report.pdf'] });
});

test('an editor that shows content shows what it’s given as its module says, and nothing shows nothing', () => {
	const seen: unknown[] = [];
	opensContent('image', 'image', (s, v) => {
		s.ref = v;
		seen.push(v);
	});
	const spaces: Partial<Record<EditorType, Space>> = {};
	assert.ok(setInput(spaces, 'image', 'image', 'image:abc'));
	setInput(spaces, 'image', 'image', '');
	setInput(spaces, 'image', 'image', null);
	assert.deepEqual(seen, ['image:abc']);
	assert.deepEqual(spaces.image, { ref: 'image:abc' });
	// Text is shown empty too; an editor whose module hasn't said how changes nothing.
	assert.ok(setInput(spaces, 'text', 'text', ''));
	assert.deepEqual(spaces.text, {});
});

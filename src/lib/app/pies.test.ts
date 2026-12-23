/* The quick menu's wedges as Preferences keeps them (`pies.ts`), Global's and an editor type's;
   Global's defaults, Add and Remove, and Quick Add's picks of before read up into the Node
   Editor's. Run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { asQuickMenus, defaultGlobal, emptyWedges, hasWedge, nodeWedge, placeWedge, readUpQuickMenus, setWedge, toggleWedge, wedgeNodeType, wedgesFor, wedgesFull } from './pies.ts';

test('the quick menu: an editor type follows Global until it sets a wedge, and again once cleared', () => {
	const save = { id: 'top:file/save', label: 'Save' };
	const grid = { id: 'node:view/grid', label: 'Grid', icon: 'lucide:grid' };
	let menus = setWedge({}, 'global', 3, save);
	assert.equal(wedgesFor(menus, 'node')[3], save);
	menus = setWedge(menus, 'node', 0, grid);
	assert.deepEqual(wedgesFor(menus, 'node').slice(0, 4), [grid, null, null, save]); // starts from Global's
	assert.equal(wedgesFor(menus, 'text')[0], null);
	menus = setWedge(setWedge(menus, 'node', 0, null), 'node', 3, null);
	assert.equal(menus.node, undefined);
	// Global emptied by hand stays so, rather than taking the defaults again.
	assert.deepEqual(setWedge(menus, 'global', 3, null).global, emptyWedges());
	assert.deepEqual(wedgesFor({}, 'node'), emptyWedges());
});

test('saved quick menus keep only what is sound', () => {
	assert.deepEqual(asQuickMenus(null), {});
	assert.deepEqual(asQuickMenus({ global: [], text: [] }), { global: emptyWedges() });
	const kept = asQuickMenus({ global: [null, { id: 'a', label: 'A', icon: 3 }, { label: 'no id' }], text: [null], node: 'x' });
	assert.deepEqual(Object.keys(kept), ['global']);
	assert.equal(kept.global!.length, 8);
	assert.deepEqual(kept.global![1], { id: 'a', label: 'A' });
	assert.equal(kept.global![2], null);
});

test("Global's defaults where a layout has none, and Quick Add's picks moved into the Node Editor's", () => {
	const fresh = readUpQuickMenus(null);
	assert.deepEqual(fresh.global!.map((w) => w?.id ?? null), [
		'top:edit/undo', 'top:edit/redo', 'top:edit/palette', 'area:max', 'area:full', 'top:edit/preferences', 'top:edit/dictate', 'top:edit/voice_note'
	]);
	assert.equal(fresh.node, undefined);
	assert.equal(defaultGlobal((s) => `[${s}]`)[0]!.label, '[Undo]');
	// A Global of one's own, emptied too, is kept.
	assert.deepEqual(readUpQuickMenus({ quick_menu: { global: [] } }).global, emptyWedges());

	// The picks of before fill the Node Editor's empty wedges in order, once each, as node types.
	const grid = { id: 'node:view/grid', label: 'Grid' };
	const up = readUpQuickMenus({ quick_menu: { node: [null, grid] }, pies: { node: { picks: ['math', 7, 'math', 'clamp'], uses: { x: 3 } } } });
	assert.deepEqual(up.node!.map((w) => w?.id ?? null), [nodeWedge('math'), 'node:view/grid', nodeWedge('clamp'), null, null, null, null, null]);
	assert.equal(wedgeNodeType(up.node![0]!.id), 'math');
	assert.equal(wedgeNodeType('node:view/grid'), undefined);
	const many = readUpQuickMenus({ pies: { node: { picks: 'abcdefghij'.split('') } } });
	assert.equal(many.node!.filter(Boolean).length, 8);
});

test('Add to and Remove from Quick Menu: the first empty wedge, an editor type starting from Global, nothing past eight', () => {
	const item = (id: string) => ({ id, label: id });
	let menus = toggleWedge({ global: setWedge({ global: defaultGlobal() }, 'global', 2, null).global }, 'global', item('top:file/backup'));
	assert.equal(menus.global![2]!.id, 'top:file/backup'); // the emptied bottom
	assert.equal(wedgesFull(menus, 'global'), true);
	assert.equal(toggleWedge(menus, 'global', item('x')), menus); // full: unchanged
	menus = toggleWedge(menus, 'text', item('top:edit/undo')); // removed from the Text Editor's own
	assert.equal(hasWedge(menus, 'text', 'top:edit/undo'), false);
	assert.equal(hasWedge(menus, 'global', 'top:edit/undo'), true);
	assert.equal(wedgesFor(menus, 'text')[1]!.id, 'top:edit/redo'); // the rest Global's, in place
	menus = toggleWedge(menus, 'text', item(nodeWedge('math')));
	assert.equal(wedgesFor(menus, 'text')[0]!.id, nodeWedge('math'));
});

test('picking a command already in another wedge moves it, so Remove finds the only one', () => {
	const a = { id: 'top:file/save', label: 'Save' };
	const b = { id: 'top:file/backup', label: 'Backup' };
	let menus = setWedge(setWedge({}, 'global', 1, a), 'global', 5, b);
	menus = placeWedge(menus, 'global', 3, a);
	assert.deepEqual(menus.global!.map((w) => w?.id ?? null), [null, null, null, a.id, null, b.id, null, null]);
	assert.equal(placeWedge(menus, 'global', 3, a).global![3], a); // the same slot: unchanged
	// An editor type starting from Global's keeps what it moved.
	const text = placeWedge(menus, 'text', 0, b);
	assert.deepEqual(text.text!.map((w) => w?.id ?? null), [b.id, null, null, a.id, null, null, null, null]);
	// Alone in its own menu, moving it leaves the menu its own.
	const own = placeWedge(setWedge({}, 'text', 0, a), 'text', 4, a);
	assert.deepEqual(own.text!.map((w) => w?.id ?? null), [null, null, null, null, a.id, null, null, null]);
	assert.equal(placeWedge(menus, 'global', 3, null).global![3], null);
});

test("a wedge saved for File's New Workflow runs File › Add › Workflow", () => {
	const menus = asQuickMenus({ global: [{ id: 'top:file/new', label: 'New Workflow', icon: 'lucide:workflow', path: 'Top Bar › File' }] });
	assert.deepEqual(menus.global![0], { id: 'top:file/add/workflow', label: 'New Workflow', icon: 'lucide:workflow' });
});

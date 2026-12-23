/* A data-block selector's browser as a mega menu (`data-block-browser.ts`): its tabs, the
   catalogues, the one list of a short one and the search finding each once, run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { browserFound, browserItems, byCatalogue, catalogueHeading, SHORT, type BrowserEntry, type BrowserMenu } from './data-block-browser.ts';
import { pathLeaves, tabsOf } from './mega-menu.ts';
import { search } from './popup-menu.ts';

const LABELS = { create: 'Create', recent: 'Recent', all: 'All', assets: 'Assets', unassigned: 'Unassigned' };
const entry = (id: string, more: Partial<BrowserEntry> = {}): BrowserEntry => ({ id, label: id, ...more });
const many = (n: number, more: (i: number) => Partial<BrowserEntry> = () => ({})) => Array.from({ length: n }, (_, i) => entry(`e${String(i).padStart(3, '0')}`, more(i)));
const KINDS = [{ id: 'a', label: 'As', name: 'A', icon: 'a' }, { id: 'b', label: 'Bs', name: 'B', icon: 'b' }];

test('a long list has Create, Recent, All, its kinds and Assets as tabs', () => {
	const all = many(30, (i) => ({ kind: i % 3 ? 'a' : 'b', catalogue: i % 2 ? 'Tools/Text' : null }));
	const menu: BrowserMenu = { create: [entry('new'), entry('new-b')], recent: all.slice(0, 5), all, kinds: KINDS, assets: [all[1], entry('group')] };
	const tabs = tabsOf(browserItems(menu, LABELS, 'Things'));
	assert.deepEqual(tabs.map((t) => t.id), ['create', 'recent', 'all', 'kind:a', 'kind:b', 'assets']);
	// Recent in its order, one untitled group; All by catalogue, Unassigned last.
	assert.deepEqual(tabs[1].groups.map((g) => g.title || undefined), [undefined]);
	assert.deepEqual(tabs[1].groups[0].entries.map((e) => (e.kind === 'item' ? e.item.id : '')), all.slice(0, 5).map((e) => e.id));
	assert.deepEqual(tabs[2].groups.map((g) => g.title), ['Tools › Text', 'Unassigned']);
	// An item in several tabs is found once.
	const found = search(pathLeaves(browserItems(menu, LABELS, 'Things')), 'e001');
	assert.equal(found.filter((i) => i.id === 'e001').length, 1);
});

test('one thing to make is a tab that acts; one kind has no tabs of its own', () => {
	const all = many(SHORT + 1, () => ({ kind: 'a' }));
	const tabs = tabsOf(browserItems({ create: [entry('new', { label: 'New Thing' })], recent: [], all, kinds: KINDS }, LABELS, 'Things'));
	assert.deepEqual(tabs.map((t) => t.id), ['create', 'all']); // Recent empty, so left out
	assert.equal(tabs[0].action?.id, 'create');
	assert.equal(tabs[0].label, 'Create');
	const only = tabs[0].groups[0].entries[0];
	assert.ok(only.kind === 'item' && only.item.label === 'New Thing');
});

test('a short list is one list: Create, the catalogues, then assets not among them', () => {
	const all = [entry('x', { catalogue: 'Mine' }), entry('y')];
	const items = browserItems({ create: [entry('new')], recent: all, all, kinds: KINDS, assets: [entry('group')] }, LABELS, 'Things');
	const tabs = tabsOf(items);
	assert.equal(tabs.length, 1);
	assert.equal(tabs[0].action, undefined);
	assert.deepEqual(tabs[0].groups.map((g) => g.title), ['Create', 'Mine', 'Unassigned', 'Assets']);
});

test('nothing catalogued has no heading', () => {
	const groups = byCatalogue([entry('x'), entry('y')], 'k', 'Unassigned');
	assert.equal(groups.length, 1);
	assert.equal(groups[0].label, '');
	assert.deepEqual(pathLeaves([{ id: 'tab', label: 'Recent', children: groups }]).map((i) => i.hint), ['Recent', 'Recent']);
});

test('search keys on id: two of one name in a catalogue are both found, one item in two tabs once', () => {
	const all = [...many(SHORT), entry('a', { label: 'Notes', catalogue: 'Mine' }), entry('b', { label: 'Notes', catalogue: 'Mine' })];
	const items = browserItems({ create: [], recent: [all[SHORT]], all }, LABELS, 'Things');
	assert.deepEqual(search(pathLeaves(items), 'Notes').map((i) => i.id), ['a', 'b']);
});

test('what isn’t catalogued is under its headings in the order given; lists of its own are tabs', () => {
	const all = many(SHORT + 2, (i) => ({ group: i < 2 ? 'Pinned' : i < 6 ? 'Today' : 'Yesterday' }));
	const menu: BrowserMenu = { create: [], recent: all.slice(0, 3), all, lists: [{ id: 'pinned', label: 'Pinned', icon: 'pin', entries: all.slice(0, 2) }, { id: 'none', label: 'None', icon: 'x', entries: [] }] };
	const tabs = tabsOf(browserItems(menu, LABELS, 'Chats'));
	assert.deepEqual(tabs.map((t) => t.id), ['recent', 'list:pinned', 'all']);
	assert.deepEqual(tabs[2].groups.map((g) => g.title), ['Pinned', 'Today', 'Yesterday']);
	// Mixed with a catalogue, the catalogue wins.
	assert.deepEqual(byCatalogue([entry('x', { group: 'G', catalogue: null })], 'k', 'Unassigned').map((g) => g.label), ['']);
});

test('nothing at all says so', () => {
	const tabs = tabsOf(browserItems({ create: [entry('new')], recent: [], all: [], empty: 'No texts' }, LABELS, 'Texts'));
	const last = tabs[0].groups.at(-1)!.entries[0];
	assert.ok(last.kind === 'item' && last.item.label === 'No texts' && last.item.disabled);
});

test('a catalogue’s path is its heading, empty parts dropped', () => {
	assert.equal(catalogueHeading('Tools/Text'), 'Tools › Text');
	assert.equal(catalogueHeading('/Tools//Text/'), 'Tools › Text');
});

test('what a browser’s own search found is shown as given, once, not searched again by label', () => {
	const all = many(30);
	const menu: BrowserMenu = { create: [], recent: all.slice(0, 5), all };
	const leaves = pathLeaves(browserItems(menu, LABELS, 'Chats'));
	// Found by words only its messages hold, in the engine's order, e001 listed in two tabs.
	const found = { query: 'harbour', ids: ['e020', 'e001', 'gone'] };
	assert.deepEqual(browserFound(leaves, ' harbour ', found, search).map((i) => i.id), ['e020', 'e001']);
	// Until it answers for what's typed now, the labels are searched.
	assert.deepEqual(browserFound(leaves, 'e002', found, search).map((i) => i.id), ['e002']);
	assert.deepEqual(browserFound(leaves, 'e002', null, search).map((i) => i.id), ['e002']);
});

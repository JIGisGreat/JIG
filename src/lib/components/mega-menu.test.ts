/* The mega menu's layout (`mega-menu.ts`): tabs, groups in balanced columns, moving by key and the
   path searching names, run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { columnsOf, cutColumns, itemRows, moveFrom, orphaned, pathLeaves, rowsOf, tabsOf, tallestRows, type MegaGroup } from './mega-menu.ts';
import type { PopupMenuItem } from './popup-menu.ts';

const leaf = (id: string, more: Partial<PopupMenuItem> = {}): PopupMenuItem => ({ id, label: id, ...more });
const menu = (label: string, children: PopupMenuItem[], more: Partial<PopupMenuItem> = {}): PopupMenuItem => ({ id: `m:${label}`, label, children, ...more });
const group = (key: string, n: number): MegaGroup => ({ key, title: key, entries: Array.from({ length: n }, (_, i) => ({ kind: 'item', key: `${key}/${i}`, item: leaf(`${key}${i}`) })) });
const titles = (columns: MegaGroup[][]) => columns.map((c) => c.map((g) => g.key));

test('a tab is a top-level submenu; its submenus are groups, deeper ones titles, its own items grouped by hint', () => {
	const tabs = tabsOf([
		leaf('loose'),
		menu('Utilities', [
			menu('Text', [menu('Find', [leaf('find'), menu('Regex', [leaf('match')])]), leaf('join', { separator: true })]),
			leaf('asset', { hint: 'Mine' }),
			leaf('plain'),
			leaf('other', { hint: 'Mine', separator: true })
		], { separator: true })
	]);
	// An item outside a submenu is a tab that acts, its body one item doing the same, not a
	// separator, under its `item_label` if it has one; an empty submenu has no tab.
	assert.equal(tabs.length, 2);
	assert.equal(tabs[0].action?.id, 'loose');
	assert.equal(tabs[0].groups.length, 1);
	assert.equal(tabs[0].groups[0].title, undefined);
	const acts = tabs[0].groups[0].entries.map((e) => (e.kind === 'item' ? `${e.item.id}:${e.item.label}` : e.kind));
	assert.deepEqual(acts, ['loose:loose']);
	const named = tabsOf([leaf('canvas', { label: 'Canvas', item_label: 'New Canvas', separator: true })])[0];
	const only = named.groups[0].entries[0];
	assert.equal(named.label, 'Canvas');
	assert.ok(only.kind === 'item' && only.item.label === 'New Canvas' && !only.item.separator);
	// Right from the tab goes to it.
	assert.equal(moveFrom(itemRows(columnsOf(named.groups, 3)), null, 'down'), only.key);
	assert.equal(tabsOf([menu('Empty', [])]).length, 0);
	const tab = tabs[1];
	assert.equal(tab.action, undefined);
	assert.equal(tab.separator, true);
	assert.deepEqual(tab.groups.map((g) => g.title), [undefined, 'Text', 'Mine']); // unhinted first
	const text = tab.groups[1].entries.map((e) => (e.kind === 'item' ? e.item.id : e.kind === 'title' ? `# ${e.label}` : '—'));
	assert.deepEqual(text, ['# Find', 'find', '# Find › Regex', 'match', '—', 'join']);
	const mine = tab.groups[2].entries.map((e) => (e.kind === 'item' ? e.item.id : '—'));
	assert.deepEqual(mine, ['asset', '—', 'other']);
	assert.equal(tab.groups[2].entries[0].kind === 'item' && tab.groups[2].entries[0].item.hint, undefined); // its title says it
});

test('columns keep the order and are as even as whole groups allow', () => {
	const groups = [group('a', 4), group('b', 4), group('c', 4), group('d', 4)];
	assert.deepEqual(titles(columnsOf(groups, 2)), [['a', 'b'], ['c', 'd']]);
	assert.deepEqual(titles(columnsOf(groups, 3)).flat(), ['a', 'b', 'c', 'd']);
	assert.equal(columnsOf(groups, 3).length, 3);
	assert.deepEqual(titles(columnsOf(groups, 8)), [['a'], ['b'], ['c'], ['d']]); // never an empty column
	assert.deepEqual(columnsOf([], 3), []);
	const lop = columnsOf([group('a', 2), group('b', 2), group('c', 12)], 2);
	assert.deepEqual(titles(lop)[0], ['a', 'b']);
});

test('a group taller than an even share but not the view is kept whole, the balance as before', () => {
	// System in Utilities: taller than a third of the tab, short enough for a column of the view.
	const groups = [group('a', 6), group('b', 6), group('system', 24), group('c', 6), group('d', 6)];
	const whole = columnsOf(groups, 3, 30);
	assert.equal(whole.flat().filter((g) => g.title === 'system').length, 1);
	assert.ok(whole.flat().every((g) => !g.continued));
	assert.deepEqual(titles(whole).flat(), ['a', 'b', 'system', 'c', 'd']);
	// The same view too short for it: split, as by an even share.
	assert.deepEqual(columnsOf(groups, 3, 20), columnsOf(groups, 3, 0));
	assert.ok(columnsOf(groups, 3, 20).flat().filter((g) => g.title === 'system').length > 1);
});

test('a group taller than the view is split, its later parts continued under its title', () => {
	const columns = columnsOf([group('big', 40), group('small', 4)], 3, 30);
	assert.equal(columns.length, 3);
	const parts = columns.flat().filter((g) => g.title === 'big');
	assert.ok(parts.length > 1);
	assert.ok(parts.slice(1).every((p) => p.continued));
	assert.equal(parts.reduce((n, p) => n + p.entries.length, 0), 40);
	const tallest = Math.max(...columns.map((c) => c.reduce((n, g) => n + rowsOf(g), 0)));
	assert.ok(tallest < rowsOf(group('big', 40)) / 2);
});

test('a part that goes on under a smaller title starts with it again, marked continued; not an item', () => {
	const entries: MegaGroup['entries'] = [{ kind: 'title', key: 't', label: 'Find' }, ...Array.from({ length: 40 }, (_, i) => ({ kind: 'item' as const, key: `i${i}`, item: leaf(`i${i}`) }))];
	const columns = columnsOf([{ key: 'g', title: 'Text', entries }], 3, 30);
	const parts = columns.flat();
	assert.ok(parts.length > 1);
	for (const p of parts.slice(1)) {
		assert.equal(p.continued, true);
		assert.equal(p.title, 'Text');
		assert.deepEqual(p.entries[0], { kind: 'title', key: `t+${parts.indexOf(p)}`, label: 'Find', continued: true });
	}
	const rows = itemRows(columns);
	assert.equal(rows.flat().length, 40); // the titles repeated aren't items
	assert.ok(rows.flat().every((r) => r.path === 'Text › Find'));
	assert.ok(rows[1][0].row >= 2.75); // under the heading and the title repeated
});

test('keys move down a column and on, and across to the nearest row', () => {
	const rows = itemRows([[group('a', 3)], [group('b', 2), group('c', 2)]]);
	assert.equal(moveFrom(rows, null, 'down'), 'a/0');
	assert.equal(moveFrom(rows, 'a/2', 'down'), 'b/0'); // on into the next column
	assert.equal(moveFrom(rows, 'a/0', 'up'), 'a/0');
	assert.equal(moveFrom(rows, 'a/1', 'right'), 'b/1');
	assert.equal(moveFrom(rows, 'c/1', 'left'), 'a/2');
	assert.equal(moveFrom(rows, 'a/1', 'left'), null); // back to the tabs
	assert.equal(moveFrom(rows, 'b/0', 'right'), 'b/0');
	assert.equal(rows[1][2].path, 'c');
});

test("searching names each item's path, its own hint after", () => {
	const found = pathLeaves([menu('Media', [menu('Generate', [leaf('draw'), leaf('asset', { hint: 'Mine › Pictures' })])]), menu('Empty', [])]);
	assert.deepEqual(found.map((i) => [i.id, i.hint]), [['draw', 'Media › Generate'], ['asset', 'Media › Generate › Mine › Pictures']]);
	// An untitled group (a browser's Recent) adds nothing to the path.
	assert.deepEqual(pathLeaves([menu('Recent', [menu('', [leaf('last')])])]).map((i) => i.hint), ['Recent']);
});

test('columns are drawn a page at a time: cut at a row, the group there cut short', () => {
	const columns = [[group('a', 10), group('b', 10)], [group('c', 3)]];
	const { columns: cut, cut: was } = cutColumns(columns, 15);
	assert.equal(was, true);
	assert.deepEqual(titles(cut), [['a', 'b'], ['c']]);
	assert.ok(cut[0][1].entries.length < 10 && cut[0][1].entries.length > 0);
	assert.equal(cutColumns(columns, 100).cut, false);
});

test('a heading the bottom of the view would show without its first items goes below it', () => {
	const marks = [{ top: 0, keep: 60 }, { top: 300, keep: 380 }, { top: 500, keep: 620 }];
	assert.deepEqual(orphaned(marks, 400), null); // all in view, or only the last item cut
	assert.deepEqual(orphaned(marks, 360), { index: 1, by: 60 });
	assert.deepEqual(orphaned(marks, 299), null); // wholly below the view
	assert.deepEqual(orphaned([{ top: 0, keep: 900 }], 400), null); // at the top it stays
});

test('a menu sized to what it holds is as tall as its tallest tab', () => {
	const tab = (id: string, groups: MegaGroup[]) => ({ id, label: id, separator: false, groups });
	const short = tab('short', [group('a', 2)]);
	const long = tab('long', [group('b', 6), group('c', 6)]);
	assert.equal(tallestRows([short], 3), rowsOf(group('a', 2)));
	// Two groups in two columns side by side; in one column on top of each other.
	assert.equal(tallestRows([short, long], 2), rowsOf(group('b', 6)));
	assert.equal(tallestRows([short, long], 1), 2 * rowsOf(group('b', 6)));
	assert.equal(tallestRows([], 3), 0);
});

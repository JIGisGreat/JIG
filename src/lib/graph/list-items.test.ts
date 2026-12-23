/* A List's items as its widget edits them (./list-items.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { asList, fieldOf, moved, newItem, renamedField, replaced, rowText, withField } from './list-items.ts';

const LINKS = [{ name: 'Label' }, { name: 'Link', kind: 'link' as const }];

test('any value is a list as the engine makes one', () => {
	assert.deepEqual(asList(['a']), ['a']);
	assert.deepEqual(asList('Fast\n\n  Local \n'), ['Fast', 'Local']);
	assert.deepEqual(asList('["a", "b"]'), ['a', 'b']);
	assert.deepEqual(asList('[not json'), ['[not json']);
	assert.deepEqual(asList(null), []);
	assert.deepEqual(asList({ a: 1 }), [{ a: 1 }]);
});

test("a record's field is read by name, case and spaces aside, and set where it was", () => {
	const item = { label: 'About', link: 'page:layout:a', icon: 'lucide:info' };
	assert.equal(fieldOf(item, 'Label'), 'About');
	assert.equal(fieldOf(item, 'Badge'), '');
	assert.equal(fieldOf('text', 'Label', true), 'text');
	assert.deepEqual(withField(item, LINKS, 'Label', 'Who'), { label: 'Who', link: 'page:layout:a', icon: 'lucide:info' });
	// Text in a list of records becomes its first field.
	assert.deepEqual(withField('Docs', LINKS, 'Link', '/docs/'), { Label: 'Docs', Link: '/docs/' });
});

test("a row shows an item's first field with a value, and a new item is named", () => {
	assert.equal(rowText({ Label: '', Link: 'x' }, LINKS), 'x');
	assert.equal(rowText('Fast', []), 'Fast');
	assert.deepEqual(newItem(LINKS, 'Item 2'), { Label: 'Item 2', Link: '' });
	assert.equal(newItem([], 'Item 2'), 'Item 2');
});

test('items are moved and replaced inside the list, and a field renamed keeps its values', () => {
	assert.deepEqual(moved(['a', 'b', 'c'], 2, -1), ['a', 'c', 'b']);
	const rows = ['a'];
	assert.equal(moved(rows, 0, -1), rows);
	assert.deepEqual(replaced(['a', 'b'], 1, 'B'), ['a', 'B']);
	assert.deepEqual(renamedField([{ title: 'A', Link: '' }, 'text'], 'Title', 'Name'), [{ Name: 'A', Link: '' }, 'text']);
	assert.equal(renamedField('x', 'a', 'b'), 'x');
	// One with the new name already keeps both, as the engine's rename does (E141).
	assert.deepEqual(renamedField([{ Title: 'old', Name: 'new' }], 'Title', 'Name'), [{ Title: 'old', Name: 'new' }]);
	assert.deepEqual(renamedField([{ Title: 'A' }], 'Title', 'title'), [{ title: 'A' }]);
});

/* What an item of a Repeat's list sets
   (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item), run by `npm run
   test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fieldOf, fieldsOf } from './items.ts';

const params = [
	{ id: 'title', name: 'Title' },
	{ id: 'p2', name: 'Image URL' },
	{ id: 'link', name: 'Link' }
];

test("an item's fields set the parameters of the same id or name", () => {
	assert.deepEqual(fieldsOf({ title: 'One', image_url: 'a.png', other: 1 }, params), { title: 'One', p2: 'a.png' });
	assert.deepEqual(fieldsOf({ Title: 'Two', LINK: 'x' }, params), { title: 'Two', link: 'x' });
	// Its id first, then a field that only differs in case or spacing.
	assert.deepEqual(fieldsOf({ title: 'id', Title: 'name' }, params), { title: 'id' });
});

test('anything but an object sets the first parameter', () => {
	assert.deepEqual(fieldsOf('Ada', params), { title: 'Ada' });
	assert.deepEqual(fieldsOf([1, 2], params), { title: [1, 2] });
	assert.deepEqual(fieldsOf('Ada', []), {});
	assert.deepEqual(fieldsOf(null, params), {});
});

test('an item binding shows a field of the item, or the item itself', () => {
	const item = { name: 'llama3', Size_GB: 4 };
	assert.equal(fieldOf(item, 'name'), 'llama3');
	assert.equal(fieldOf(item, 'size gb'), 4);
	assert.equal(fieldOf(item, 'missing'), undefined);
	assert.equal(fieldOf('plain', undefined), 'plain');
	assert.equal(fieldOf('plain', 'name'), undefined);
	assert.deepEqual(fieldOf(item, ''), item);
});

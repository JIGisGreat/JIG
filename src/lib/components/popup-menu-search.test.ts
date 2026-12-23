/* What searching a menu lists first (`popup-menu.ts`'s `search`), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { search, type PopupMenuItem } from './popup-menu.ts';

const leaf = (id: string, more: Partial<PopupMenuItem> = {}): PopupMenuItem => ({ id, label: id, ...more });
const ids = (items: PopupMenuItem[]) => items.map((i) => i.id);

test('a label that is the query comes first, however close the others are', () => {
	const leaves = [leaf('Blur Image'), leaf('Blur (Float)'), leaf('Blur')];
	assert.equal(search(leaves, 'blur')[0].id, 'Blur');
});

test('of names as close, the boosted come first (Text and Images before the rest)', () => {
	const leaves = [leaf('Media Trim'), leaf('Trim String', { boost: 8 })];
	assert.deepEqual(ids(search(leaves, 'trim')), ['Trim String', 'Media Trim']);
});

test('a boost does not lift a worse match over a better one', () => {
	const leaves = [leaf('Rotate'), leaf('Something with rot inside', { boost: 8 })];
	assert.equal(search(leaves, 'rotate')[0].id, 'Rotate');
});

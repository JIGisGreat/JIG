/* A Link List's items as they're edited (./link-rows.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { linkRows } from './link-rows.ts';

test("an item's Label and Link are read by name, its other fields kept, text both", () => {
	assert.deepEqual(linkRows(['https://a.example', { Title: 'About', url: 'page:layout:a', icon: 'lucide:info' }, null]), [
		{ label: 'https://a.example', link: 'https://a.example' },
		{ icon: 'lucide:info', label: 'About', link: 'page:layout:a' },
		{ label: '', link: '' }
	]);
	assert.deepEqual(linkRows('not a list'), []);
});

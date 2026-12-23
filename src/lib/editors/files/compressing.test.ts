/* What Compress takes in a File Browser: run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { compressing } from './compressing.ts';

const at = (path: string) => ({ path });

test('the selection, or the entry right-clicked when nothing is selected', () => {
	assert.deepEqual(compressing([at('/f/a'), at('/f/b')], at('/f/a')), [at('/f/a'), at('/f/b')]);
	assert.deepEqual(compressing([], at('/f/c')), [at('/f/c')]);
	assert.deepEqual(compressing([], null), []);
});

test("what's inside another selected is left to it, and each is taken once", () => {
	const got = compressing([at('/f/photos/a.txt'), at('/f/photos'), at('/f/photos'), at('/f/photos2')], null);
	assert.deepEqual(got, [at('/f/photos'), at('/f/photos2')]);
	assert.deepEqual(compressing([at('C:\\f\\x\\y'), at('C:\\f\\x')], null), [at('C:\\f\\x')]);
});

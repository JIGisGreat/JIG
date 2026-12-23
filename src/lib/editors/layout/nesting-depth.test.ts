/* Widgets drawn in full only to a depth (`nesting-depth.ts`). Run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { NESTED_WIDGETS, tooDeep } from './nesting-depth.ts';

test('widgets are drawn in full to NESTED_WIDGETS deep, then named', () => {
	const chain = (n: number) => Array.from({ length: n }, (_, i) => `w${i}`);
	assert.equal(tooDeep([]), false);
	assert.equal(tooDeep(chain(NESTED_WIDGETS - 1)), false);
	assert.equal(tooDeep(chain(NESTED_WIDGETS)), true);
	// Far past where drawing used to stall (30) and overflow (150): a note, never a walk down.
	assert.equal(tooDeep(chain(150)), true);
});

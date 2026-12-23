/* How well one colour reads on another (./contrast.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { contrast, over } from './contrast.ts';

test('a colour with alpha is what it looks like over another; black on white is 21:1 (268d)', () => {
	assert.equal(over('#000000ff', '#ffffff'), '#000000');
	assert.equal(over('#00000000', '#ffffff'), '#ffffff');
	assert.equal(over('#00000080', '#ffffff'), '#7f7f7f');
	assert.equal(over('#123456', '#ffffff'), '#123456');
	assert.equal(Math.round(contrast('#000000', '#ffffff')), 21);
});

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { step } from './list-keys.ts';

const order = ['a', 'b', 'c', 'd'];
const key = (k: string, shiftKey = false) => ({ key: k, shiftKey }) as KeyboardEvent;

test('arrows, Home and End move; Shift extends from where it was started, and back', () => {
	assert.deepEqual(step(key('ArrowDown'), order, { keys: [], anchor: null }), { keys: ['a'], anchor: 'a', at: 'a' });
	assert.deepEqual(step(key('End'), order, { keys: ['a'], anchor: 'a' })?.keys, ['d']);
	const two = step(key('ArrowDown', true), order, { keys: ['b'], anchor: 'b' })!;
	assert.deepEqual(two.keys, ['b', 'c']);
	const back = step(key('ArrowUp', true), order, two)!;
	assert.deepEqual(back.keys, ['b']);
	assert.deepEqual(step(key('ArrowUp', true), order, back)?.keys, ['a', 'b']);
	assert.deepEqual(step(key('Home', true), order, { keys: ['c'], anchor: 'c' })?.keys, ['a', 'b', 'c']);
	assert.equal(step(key('x'), order, { keys: [], anchor: null }), null);
});

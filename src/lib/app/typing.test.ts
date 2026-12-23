/* Which keys belong to the control they're pressed in: run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { typing } from './typing.ts';

const press = (key: string, target: object | null) => typing({ key, target: target as EventTarget | null });
const input = (type: string) => ({ tagName: 'INPUT', type });

test('a text field, a text area, a select and contenteditable take every key', () => {
	for (const el of [input('text'), { tagName: 'TEXTAREA' }, { tagName: 'SELECT' }, { tagName: 'DIV', isContentEditable: true }]) {
		assert.equal(press('x', el), true);
		assert.equal(press(' ', el), true);
	}
	assert.equal(press('x', { tagName: 'DIV' }), false);
	assert.equal(press('x', null), false);
});

test('a check box or a radio keeps Space and Enter, a radio its arrows too; other keys go to the area (QA-116)', () => {
	for (const type of ['checkbox', 'radio']) {
		assert.equal(press(' ', input(type)), true, type);
		assert.equal(press('Enter', input(type)), true, type);
		assert.equal(press('x', input(type)), false, type);
		assert.equal(press('Delete', input(type)), false, type);
	}
	assert.equal(press('ArrowDown', input('radio')), true);
	assert.equal(press('ArrowDown', input('checkbox')), false);
	assert.equal(press('Enter', input('button')), true);
	assert.equal(press('a', input('submit')), false);
});

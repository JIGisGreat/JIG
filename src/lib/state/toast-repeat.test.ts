import { test } from 'node:test';
import assert from 'node:assert/strict';
import { repeatOf } from './toast-repeat.ts';

test('a toast saying the same as one shown is its repeat', () => {
	const shown = [
		{ id: 'a', type: 'info', message: 'Put the caret in a text field first' },
		{ id: 'b', type: 'error', message: 'Put the caret in a text field first' }
	];
	assert.equal(repeatOf(shown, { id: 'c', type: 'info', message: 'Put the caret in a text field first' })?.id, 'a');
	assert.equal(repeatOf(shown, { id: 'c', type: 'error', message: 'Put the caret in a text field first' })?.id, 'b');
	assert.equal(repeatOf(shown, { id: 'c', type: 'info', message: 'Something else' }), undefined);
	// Another place or other buttons are another toast.
	assert.equal(repeatOf(shown, { id: 'c', type: 'info', message: 'Put the caret in a text field first', tray: true }), undefined);
	assert.equal(repeatOf(shown, { id: 'c', type: 'info', message: 'Put the caret in a text field first', actions: [{ label: 'Open' }] }), undefined);
});

/* What's wrong with what's typed in a widget's control (./checks.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { problem } from './checks.ts';

const props = (set: Record<string, unknown>) => (id: string) => set[id];

test('Required: nothing is wrong only when it is required', () => {
	assert.equal(problem('textfield', props({}), ''), undefined);
	assert.deepEqual(problem('textfield', props({ required: true }), '  '), { kind: 'required' });
	assert.deepEqual(problem('switch', props({ required: true }), false), { kind: 'required' });
	assert.deepEqual(problem('checkboxes', props({ required: true }), []), { kind: 'required' });
	assert.deepEqual(problem('rating', props({ required: true }), 0), { kind: 'required' });
	assert.equal(problem('switch', props({ required: true }), true), undefined);
	// Those that always hold something don't take it.
	assert.equal(problem('slider', props({ required: true }), null), undefined);
});

test('A Text Field checks its kind', () => {
	const email = props({ kind: 'email' });
	assert.equal(problem('textfield', email, 'sam@example.ca'), undefined);
	for (const bad of ['sam', 'sam@', 'sam@example', 'sam @example.ca', '@example.ca']) assert.deepEqual(problem('textfield', email, bad), { kind: 'email' }, bad);
	const url = props({ kind: 'url' });
	for (const good of ['https://example.ca/page', 'example.ca', 'http://localhost:8080', 'example.ca:8080/page']) assert.equal(problem('textfield', url, good), undefined, good);
	for (const bad of ['example', 'not a site', 'https://', 'mailto:sam@example.ca', 'ftp://example.ca', 'javascript:alert(1)']) assert.deepEqual(problem('textfield', url, bad), { kind: 'url' }, bad);
	assert.equal(problem('textfield', props({ kind: 'text' }), 'anything'), undefined);
});

test('A number checks its Min, Max and Whole Numbers', () => {
	const p = props({ min: '1', max: ' 10 ', integer: true });
	assert.equal(problem('number', p, 5), undefined);
	assert.deepEqual(problem('number', p, 0), { kind: 'min', n: 1 });
	assert.deepEqual(problem('number', p, 11), { kind: 'max', n: 10 });
	assert.deepEqual(problem('number', p, 2.5), { kind: 'integer' });
	assert.equal(problem('number', props({ min: '', max: '' }), -1e9), undefined);
	assert.deepEqual(problem('counter', props({ max: '3' }), 4), { kind: 'max', n: 3 });
});

test('Dates, times, phones, colours and codes check their shapes', () => {
	const none = props({});
	assert.equal(problem('date', none, '2026-02-28'), undefined);
	assert.deepEqual(problem('date', none, '2026-02-30'), { kind: 'date' });
	assert.deepEqual(problem('calendar', none, '28/02/2026'), { kind: 'date' });
	assert.equal(problem('time', none, '23:59'), undefined);
	assert.deepEqual(problem('time', none, '24:00'), { kind: 'time' });
	assert.equal(problem('phone', none, '+15551234567'), undefined);
	assert.deepEqual(problem('phone', none, '+1555'), { kind: 'phone' });
	assert.equal(problem('colour', none, '#3B82F6'), undefined);
	assert.deepEqual(problem('colour', none, 'blue'), { kind: 'colour' });
	assert.equal(problem('code', props({ length: 4 }), '1234'), undefined);
	assert.deepEqual(problem('code', props({ length: 4 }), '123'), { kind: 'length', n: 4 });
	assert.deepEqual(problem('code', props({ length: 4 }), '12a4'), { kind: 'digits' });
	assert.equal(problem('code', props({ length: 4, kind: 'alphanumeric' }), '12a4'), undefined);
});

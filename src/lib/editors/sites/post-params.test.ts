import assert from 'node:assert/strict';
import { test } from 'node:test';
import { jsonText, jsonValue, paramHints } from './post-params.ts';

test('a parameter’s widget is the one for what’s bound to it', () => {
	const components = [{ id: 'i', type: 'image', parent: null, props: { src: { kind: 'param' as const, param: 'p' } }, on: {} }];
	const hints = paramHints({ components, surface: {} }, 'p', (type, id) => (type === 'image' && id === 'src' ? { subtype: 'file_path', picture: 'shown' } : undefined));
	assert.equal(hints.picture, 'shown');
	assert.deepEqual(paramHints({ components, surface: {} }, 'other', () => undefined), {});
});

test('a date parameter has a date’s widget', () => {
	assert.deepEqual(paramHints({ components: [], surface: {} }, 'p', () => undefined, 'datetime'), { subtype: 'date' });
});

test('a JSON parameter is stored parsed, and not at all while it doesn’t parse', () => {
	assert.deepEqual(jsonValue('{"a": [1]}'), { a: [1] });
	assert.equal(jsonValue('{"a":'), undefined);
	assert.equal(jsonValue('  '), '');
	assert.equal(jsonText({ a: 1 }, undefined), '{"a":1}');
	assert.equal(jsonText({ a: 1 }, '{ "a": 1 }'), '{ "a": 1 }');
	assert.equal(jsonText(1, '1.0'), '1.0');
	assert.equal(jsonText({ a: 2 }, '{"a":1}'), '{"a":2}');
	// Text is shown quoted, so it's still JSON; a list written as text, as it's written.
	assert.equal(jsonText('quoted', undefined), '"quoted"');
	assert.equal(jsonText('[1, 2]', undefined), '[1, 2]');
	assert.equal(jsonText(null, undefined), '');
});

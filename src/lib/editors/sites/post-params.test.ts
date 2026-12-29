import assert from 'node:assert/strict';
import { test } from 'node:test';
import { paramHints } from './post-params.ts';

test('a parameter’s widget is the one for what’s bound to it', () => {
	const components = [{ id: 'i', type: 'image', parent: null, props: { src: { kind: 'param' as const, param: 'p' } }, on: {} }];
	const hints = paramHints({ components, surface: {} }, 'p', (type, id) => (type === 'image' && id === 'src' ? { subtype: 'file_path', picture: 'shown' } : undefined));
	assert.equal(hints.picture, 'shown');
	assert.deepEqual(paramHints({ components, surface: {} }, 'other', () => undefined), {});
});

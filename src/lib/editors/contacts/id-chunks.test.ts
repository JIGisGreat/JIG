import assert from 'node:assert/strict';
import { test } from 'node:test';
import { idChunks } from './id-chunks.ts';

test('ids are split by the length of their query, none lost', () => {
	const ids = Array.from({ length: 500 }, (_, i) => `${i}-${'é'.repeat(120)}`);
	const chunks = idChunks(ids);
	assert.deepEqual(chunks.flat(), ids);
	for (const c of chunks) assert.ok(new URLSearchParams(c.map((id) => ['ids', id])).toString().length <= 6000);
	assert.deepEqual(idChunks(['a', 'b']), [['a', 'b']]);
	assert.deepEqual(idChunks(['long', 'b'], 3), [['long'], ['b']]);
	assert.deepEqual(idChunks([]), []);
});

/* Browse's search in the engine (docs/editors/chat/chat-editor.md): only the latest text's answer
 * counts, and clearing drops what was found. Run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { latestSearch } from './latest-search.ts';

const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));

test('an answer for earlier text that lands late is ignored', async () => {
	const waiting = new Map<string, (a: string) => void>();
	const taken: string[] = [];
	let cleared = 0;
	const s = latestSearch((q) => new Promise<string>((r) => waiting.set(q, r)), (q, a) => taken.push(`${q}=${a}`), () => cleared++, 0);
	s.search('har');
	await tick();
	s.search('harb');
	await tick();
	// The later text answers first, then the earlier one: only the later is taken.
	waiting.get('harb')!('B');
	await tick();
	waiting.get('har')!('A');
	await tick();
	assert.deepEqual(taken, ['harb=B']);
	assert.equal(cleared, 0);
});

test('clearing the text drops what was found, and an answer still on its way with it', async () => {
	let answer: (a: string) => void = () => {};
	const taken: string[] = [];
	let cleared = 0;
	const s = latestSearch((_q) => new Promise<string>((r) => (answer = r)), (q) => taken.push(q), () => cleared++, 0);
	s.search('tide');
	await tick();
	s.search('  ');
	assert.equal(cleared, 1);
	answer('late');
	await tick();
	assert.deepEqual(taken, []);
});

/* The Web Templates a layout is drawn in (./template-chain.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chainOf, givenByName, wouldLoop, type ChainLayout } from './template-chain.ts';

const book = (...ws: ChainLayout[]) => {
	const by = new Map(ws.map((w) => [w.key, w]));
	return (key: string) => by.get(key);
};
const web = (key: string, template: string | null = null): ChainLayout => ({ key, type: 'web_template', template });

test('a template’s chain is it and its parents, innermost first', () => {
	const get = book(web('a', 'b'), web('b', 'c'), web('c'));
	assert.deepEqual(chainOf('a', get).map((w) => w.key), ['a', 'b', 'c']);
	assert.deepEqual(chainOf(null, get), []);
	assert.deepEqual(chainOf('none', get), []);
});

test('the chain ends at one that’s missing, isn’t a web template, or repeats', () => {
	assert.deepEqual(chainOf('a', book(web('a', 'gone'))).map((w) => w.key), ['a']);
	assert.deepEqual(chainOf('a', book(web('a', 'p'), { key: 'p', type: 'page' })).map((w) => w.key), ['a']);
	assert.deepEqual(chainOf('a', book(web('a', 'b'), web('b', 'a'))).map((w) => w.key), ['a', 'b']);
});

test('a long chain is followed without recursion', () => {
	const ws = Array.from({ length: 5000 }, (_, i) => web(`t${i}`, i ? `t${i - 1}` : null));
	assert.equal(chainOf('t4999', book(...ws)).length, 5000);
});

test('a parent that’s drawn in the template would loop', () => {
	const get = book(web('a', 'b'), web('b', 'c'), web('c'));
	assert.equal(wouldLoop('c', 'a', get), true);
	assert.equal(wouldLoop('c', 'c', get), true);
	assert.equal(wouldLoop('a', 'c', get), false);
});

test("a level is given the page's values by name, or else their defaults", () => {
	const page = [{ id: 'a', name: 'Features', default: ['x'] }, { id: 'b', name: 'Menu', default: null }, { id: 'c', name: 'Title', default: 'T' }];
	const template = [{ id: 'f', name: 'features' }, { id: 'm', name: 'Menu' }, { id: 't', name: 'Title' }, { id: 'o', name: 'Other' }];
	assert.deepEqual(givenByName(page, { c: 'Home' }, template), { f: ['x'], t: 'Home' });
});

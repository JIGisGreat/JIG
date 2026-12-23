/* The overviews a Docs page comes under, run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { overviewsOf } from './overviews.ts';

const page = (path: string, overview = '') => ({ path, title: path, covers: '', status: '', overview });
const set = (...pages: ReturnType<typeof page>[]) => new Map(pages.map((p) => [p.path, p]));

test('a page comes under its overviews, the nearest last', () => {
	const pages = set(page('a/README.md'), page('a/b/README.md', 'a/README.md'), page('a/b/c.md', 'a/b/README.md'));
	assert.deepEqual(overviewsOf(pages.get('a/b/c.md')!, pages).map((p) => p.path), ['a/README.md', 'a/b/README.md']);
	assert.deepEqual(overviewsOf(pages.get('a/README.md')!, pages), []);
});

test('a loop of overviews, or one that names itself or a page that is not there, ends', () => {
	const loop = set(page('x.md', 'y.md'), page('y.md', 'x.md'), page('z.md', 'z.md'), page('w.md', 'gone.md'));
	assert.deepEqual(overviewsOf(loop.get('x.md')!, loop).map((p) => p.path), ['y.md']);
	assert.deepEqual(overviewsOf(loop.get('z.md')!, loop), []);
	assert.deepEqual(overviewsOf(loop.get('w.md')!, loop), []);
});

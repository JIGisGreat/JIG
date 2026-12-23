/* A site's post types and tag templates as the Sites editor changes them (./post-types.ts), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { changedType, typeClash, sameTag, withoutTagTemplate, withoutType, withTagTemplate, withType } from './post-types.ts';
import type { PostType } from './site-rows.ts';

const projects: PostType = { id: 'projects', name: 'Projects', table: 'projects', template: null, address: '/projects/{slug}/', index_template: null, index_address: '/projects/' };

test('a post type added, changed and taken away, the rest as they are', () => {
	assert.deepEqual(withType([projects], 'Docs'), [projects, { name: 'Docs' }]);
	assert.deepEqual(changedType([projects], 'projects', { template: 'layout:p' }), [{ ...projects, template: 'layout:p' }]);
	assert.deepEqual(withoutType([projects], 'projects'), []);
	assert.equal(typeClash([projects], 'Projects'), true);
	assert.equal(typeClash([projects], ' projects! '), true);
	assert.equal(typeClash([projects], 'Docs'), false);
	assert.equal(typeClash([], 'Posts'), true);
	assert.equal(typeClash([], 'All'), true);
});

test('a tag’s templates, matched as tags are', () => {
	assert.ok(sameTag('Cats', 'cats') && sameTag('Café', 'cafe') && !sameTag('cats', 'dogs'));
	const one = withTagTemplate([], 'News', { template: 'layout:t' });
	assert.deepEqual(one, [{ tag: 'News', template: 'layout:t', post_template: null }]);
	assert.deepEqual(withTagTemplate(one, 'news', { post_template: 'layout:p' }), [{ tag: 'News', template: 'layout:t', post_template: 'layout:p' }]);
});

test('a tag’s templates taken away', () => {
	const two = [{ tag: 'News', template: 'layout:t', post_template: null }, { tag: 'Cats', template: null, post_template: 'layout:p' }];
	assert.deepEqual(withoutTagTemplate(two, 'news').map((x) => x.tag), ['Cats']);
});

test('tags are one as the engine has them (tag-cases.json, engine/tests/test_site_tags.py)', () => {
	const cases = JSON.parse(readFileSync(new URL('./tag-cases.json', import.meta.url), 'utf8')) as { a: string; b: string; same: boolean }[];
	for (const c of cases) assert.equal(sameTag(c.a, c.b), c.same, `${c.a} / ${c.b}`);
});

/* The Sites editor's Tags view (./site-tags.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { PostInfo, PublishedPage, SiteInfo } from './site-rows.ts';
import { searchedTags, tagRows } from './site-tags.ts';

const page = (address: string, more: Partial<PublishedPage> = {}): PublishedPage => ({
	address, layout: 'layout:t', title: address, values: {}, published: '', still: [], post: '', description: '',
	date: '', tags: [], tag: '', unlisted: false, url: '', behind: false, ...more
});
const post = (id: string, tags: string[], status: PostInfo['status'] = 'draft'): PostInfo => ({
	id, title: id, status, date: '', address: '', url: '', published: '', changed: false, unlisted: false, template: '', behind: false, tags
});
const site = (more: Partial<SiteInfo> = {}): SiteInfo => ({
	key: 'site:s', id: 's', name: 'Blog', address: '', theme: null, side: 'light', posts: 'posts', template: null, tag_template: 'layout:tags', page_template: null,
	submissions: 'submissions', menu: [], post_address: '/{year}/{slug}/', description: '', icon: '', image: '', source_link: false, index_template: null, index_address: '/posts/', post_types: [], tag_templates: [],
	pages: [], redirects: {}, drafts: [], url: '', folder: '', ...more
});

test('a site’s tags are its posts’, each once, with its page and how many posts have it', () => {
	const s = site({
		pages: [page('/tags/cats/', { tag: 'Cats' })],
		tag_templates: [{ tag: 'news', template: 'layout:news', post_template: null }]
	});
	const rows = tagRows(s, [post('posts:a', ['Cats', 'Dogs'], 'published'), post('posts:b', ['cats', 'Cats']), post('posts:c', [])]);
	assert.deepEqual(rows.map((r) => [r.tag, r.address, r.posts, r.published, r.template]), [
		['Cats', '/tags/cats/', 2, 1, 'layout:tags'],
		['Dogs', '', 1, 1, 'layout:tags'],
		['news', '', 0, 0, 'layout:news']
	]);
	assert.equal(rows[0].key, 'tag:cats');
	assert.deepEqual(searchedTags(rows, 'dog').map((r) => r.tag), ['Dogs']);
	assert.deepEqual(searchedTags(rows, '/tags/').map((r) => r.tag), ['Cats']);
});

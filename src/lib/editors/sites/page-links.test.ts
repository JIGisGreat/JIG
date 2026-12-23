/* The site's pages a Link can go to (./page-links.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { pageChoices, sitesOf } from './page-links.ts';
import type { PublishedPage, SiteInfo } from './site-rows.ts';

const page = (address: string, layout: string, more: Partial<PublishedPage> = {}): PublishedPage =>
	({ address, layout, title: address, post: '', tag: '', template: '', ...more }) as PublishedPage;
const site = (name: string, pages: PublishedPage[], more: Partial<SiteInfo> = {}): SiteInfo =>
	({ key: `site:${name}`, name, pages, template: null, tag_template: null, page_template: null, menu: [], ...more }) as SiteInfo;

const blog = site('Blog', [
	page('/tags/cats/', 'layout:tag', { tag: 'Cats' }),
	page('/2026/hi/', 'layout:post', { post: 'posts:1' }),
	page('/zz/', 'layout:about'),
	page('/about/', 'layout:about', { template: 'layout:frame' }),
	page('/', 'layout:home')
], { template: 'layout:post' });
const shop = site('Shop', [page('/', 'layout:shop')]);

test("a layout's site is the one that publishes or draws in it, else every one", () => {
	assert.deepEqual(sitesOf('layout:home', [blog, shop]).map((s) => s.name), ['Blog']);
	assert.deepEqual(sitesOf('layout:frame', [blog, shop]).map((s) => s.name), ['Blog']);
	assert.deepEqual(sitesOf('layout:post', [blog, shop]).map((s) => s.name), ['Blog']);
	assert.deepEqual(sitesOf('layout:new', [blog, shop]).map((s) => s.name), ['Blog', 'Shop']);
});

test('Pages come first, each once at its first address, then posts and tag pages', () => {
	const got = pageChoices('layout:home', [blog, shop]);
	assert.deepEqual(got.map((o) => [o.value, o.description]), [
		['page:layout:home', '/'],
		['page:layout:about', '/about/'],
		['post:posts:1', '/2026/hi/'],
		['tag:Cats', '/tags/cats/']
	]);
	// With several sites, each says which.
	assert.equal(pageChoices('layout:new', [blog, shop]).find((o) => o.value === 'page:layout:shop')?.description, 'Shop /');
});

test('a site’s draft Pages come after its published ones, marked', () => {
	const s = site('Blog', [page('/', 'layout:home')], { drafts: [{ layout: 'layout:about', address: '/about/', title: 'About' }] });
	assert.deepEqual(pageChoices('layout:home', [s], (w) => `Draft, ${w}`), [
		{ value: 'page:layout:home', label: '/', description: '/', icon: 'lucide:house' },
		{ value: 'page:layout:about', label: 'About', description: 'Draft, /about/' }
	]);
	assert.deepEqual(sitesOf('layout:about', [s, shop]).map((x) => x.name), ['Blog']);
});

/* The Sites editor's Templates view (./site-templates.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { PostInfo, PublishedPage, SiteInfo } from './site-rows.ts';
import { searchedTemplates, templateRows } from './site-templates.ts';

const page = (address: string, more: Partial<PublishedPage> = {}): PublishedPage =>
	({ address, layout: 'layout:p', title: address, post: '', tag: '', template: '', ...more }) as PublishedPage;
const post = (id: string, template: string): PostInfo => ({ id, template }) as PostInfo;

test('every web template, with what the site draws in each, the used first', () => {
	const site = {
		page_template: 'layout:frame', template: 'layout:post', tag_template: 'layout:old',
		pages: [page('/', { template: 'layout:frame' }), page('/shop/', { layout: 'layout:shop', template: 'layout:wide' })],
		drafts: [{ layout: 'layout:draft', address: '/d/', title: 'D' }]
	} as unknown as SiteInfo;
	const layouts = [
		{ key: 'layout:frame', name: 'Frame', type: 'web_template' },
		{ key: 'layout:post', name: 'Post', type: 'web_template' },
		{ key: 'layout:wide', name: 'Wide', type: 'web_template' },
		{ key: 'layout:spare', name: 'Aardvark', type: 'web_template' },
		{ key: 'layout:old', name: 'Old', type: 'page_template' },
		{ key: 'layout:draft', name: 'D', type: 'page', template: 'layout:wide' },
		{ key: 'layout:p', name: 'Home', type: 'page' }
	];
	const rows = templateRows(site, layouts, [post('posts:1', 'layout:post'), post('posts:2', 'layout:post')]);
	assert.deepEqual(rows.map((r) => [r.name, r.type, r.uses, r.pages, r.posts]), [
		['Frame', 'web_template', ['page'], 0, 0],
		['Old', 'page_template', ['tag'], 0, 0],
		['Post', 'web_template', ['post'], 0, 2],
		['Wide', 'web_template', [], 2, 0],
		['Aardvark', 'web_template', [], 0, 0]
	]);
	assert.deepEqual(searchedTemplates(rows, 'wi').map((r) => r.name), ['Wide']);
});

test('a template the site names that’s gone is listed, with no name', () => {
	const site = { page_template: 'layout:gone', template: null, tag_template: null, pages: [], drafts: [] } as unknown as SiteInfo;
	assert.deepEqual(templateRows(site, [], []).map((r) => [r.key, r.name, r.type]), [['layout:gone', '', '']]);
});

test('a post type’s and a tag’s templates are the site’s too', () => {
	const site = {
		page_template: null, template: null, tag_template: null, index_template: null, pages: [], drafts: [],
		post_types: [{ id: 'projects', name: 'Projects', table: 'projects', template: 'layout:project', address: '/projects/{slug}/', index_template: 'layout:index', index_address: '/projects/' }],
		tag_templates: [{ tag: 'News', template: 'layout:news', post_template: 'layout:project' }]
	} as unknown as SiteInfo;
	const layouts = ['project', 'index', 'news'].map((n) => ({ key: `layout:${n}`, name: n, type: 'web_template' }));
	assert.deepEqual(templateRows(site, layouts, []).map((r) => [r.name, r.uses]), [
		['index', ['index']],
		['news', ['tag']],
		['project', ['post']]
	]);
});

test('a template drawn in another names its chain, and the one holding it counts as used', () => {
	const site = { page_template: null, template: 'layout:post', tag_template: null, pages: [], drafts: [] } as unknown as SiteInfo;
	const layouts = [
		{ key: 'layout:site', name: 'Site Template', type: 'web_template' },
		{ key: 'layout:section', name: 'Section', type: 'web_template', template: 'layout:site' },
		{ key: 'layout:post', name: 'Post', type: 'web_template', template: 'layout:section' },
		{ key: 'layout:zz', name: 'A Spare', type: 'web_template' }
	];
	const rows = templateRows(site, layouts, []);
	assert.deepEqual(rows.map((r) => [r.name, r.inside, r.holds]), [
		['Post', ['Section', 'Site Template'], 0],
		['Section', ['Site Template'], 1],
		['Site Template', [], 1],
		['A Spare', [], 0]
	]);
});

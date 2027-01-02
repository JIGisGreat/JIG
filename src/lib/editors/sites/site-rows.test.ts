/* The Sites editor's list (./site-rows.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { counted, narrowed, placedAt, rowDate, sameAddress, shortTag, siteAddress, siteRows, siteTypes, sortRows, type PostInfo, type PublishedPage, type SiteInfo, translationsOf } from './site-rows.ts';

const page = (address: string, more: Partial<PublishedPage> = {}): PublishedPage => ({
	address, layout: 'layout:p', title: address, values: {}, published: '2026-01-01T00:00:00Z', still: [], post: '', description: '',
	date: '', tags: [], tag: '', unlisted: false, url: '', behind: false, ...more
});
const post = (id: string, more: Partial<PostInfo> = {}): PostInfo => ({
	id, title: id, status: 'draft', date: '', address: '', url: '', published: '', changed: false, unlisted: false, template: 'layout:t', behind: false, ...more
});
const site = (pages: PublishedPage[], redirects: Record<string, string> = {}): SiteInfo => ({
	key: 'site:s', id: 's', name: 'Blog', address: '', theme: null, side: 'light', posts: 'posts', template: 'layout:t', tag_template: null, page_template: null,
	submissions: 'submissions', menu: [], post_address: '/{year}/{slug}/', description: '', icon: '', image: '', source_link: false, index_template: null, index_address: '/posts/', post_types: [], tag_templates: [],
	pages, redirects, drafts: [], url: '', folder: ''
});

test('a site is its posts, each with its page, its other pages and tag pages, and its redirects', () => {
	const s = site([page('/'), page('/2026/a/', { post: 'posts:a', layout: 'layout:t' }), page('/tags/cats/', { tag: 'Cats', unlisted: true })], { '/old/': '/' });
	const rows = siteRows(s, [post('posts:a', { status: 'published', unlisted: true, title: 'A' }), post('posts:b', { title: 'B' })]);
	assert.deepEqual(rows.map((r) => [r.kind, r.key, r.status]), [
		['post', 'posts:a', 'unlisted'],
		['post', 'posts:b', 'draft'],
		['page', '/', 'published'],
		['tag', '/tags/cats/', 'unlisted'],
		['redirect', '/old/', 'redirect']
	]);
	assert.equal(rows[0].address, '/2026/a/');
	assert.equal(rows[1].layout, 'layout:t');
});

test('a draft Page is a row of its own, listed in Pages', () => {
	const s = { ...site([page('/')]), drafts: [{ layout: 'layout:d', address: '/about/', title: 'About' }] };
	const rows = siteRows(s, []);
	assert.deepEqual(rows.map((r) => [r.kind, r.key, r.status, r.address]), [
		['page', '/', 'published', '/'],
		['page', 'layout:d', 'draft', '/about/']
	]);
	assert.deepEqual(narrowed(rows, 'about', 'pages').map((r) => r.key), ['layout:d']);
});

test('the views split the rows, a redirect going with what it leads to, searched and sorted', () => {
	const s = site([page('/about/', { title: 'About us' }), page('/tags/cats/', { tag: 'Cats', title: 'Cats' }), page('/2026/a/', { post: 'posts:a' })], { '/old/': '/about/', '/was/': '/2026/a/' });
	const rows = siteRows(s, [post('posts:a', { title: 'Hello', date: '2026-02-01', status: 'published' }), post('posts:b', { title: 'Older', date: '2026-01-01' })]);
	assert.deepEqual(narrowed(rows, '', 'pages').map((r) => r.key), ['/about/', '/old/']);
	assert.deepEqual(narrowed(rows, '', 'posts').map((r) => r.key), ['posts:a', 'posts:b', '/was/']);
	assert.deepEqual(narrowed(rows, '', 'tags').map((r) => r.key), ['/tags/cats/']);
	assert.deepEqual(narrowed(rows, 'about', 'pages').map((r) => r.key), ['/about/', '/old/']);
	assert.deepEqual(narrowed(rows, '', 'templates'), []);
	const posts = narrowed(rows, '', 'posts').filter((r) => r.kind === 'post');
	assert.deepEqual(sortRows(posts, 'date', false).map((r) => r.title), ['Hello', 'Older']);
	assert.deepEqual(sortRows(posts, 'name', true).map((r) => r.title), ['Older', 'Hello']);
	assert.deepEqual(sortRows(rows, 'kind', false).map((r) => r.kind), ['page', 'post', 'post', 'tag', 'redirect', 'redirect']);
});

test('a post type has a list of its own: its posts, its index page and their redirects', () => {
	const projects = { id: 'projects', name: 'Projects', table: 'projects', template: 'layout:p', address: '/projects/{slug}/', index_template: 'layout:i', index_address: '/projects/' };
	const s = {
		...site([page('/projects/', { index: 'projects', title: 'Projects' }), page('/projects/shed/', { post: 'projects:shed', post_type: 'projects' }), page('/tags/cats/', { tag: 'Cats' })], { '/old-shed/': '/projects/shed/' }),
		post_types: [projects]
	};
	const rows = siteRows(s, [post('posts:a', { title: 'A' }), post('projects:shed', { title: 'Shed', type: 'projects', status: 'published' })]);
	assert.deepEqual(narrowed(rows, '', 'posts').map((r) => r.key), ['posts:a']);
	assert.deepEqual(narrowed(rows, '', 'posts', 'projects').map((r) => [r.kind, r.key]), [['post', 'projects:shed'], ['index', '/projects/'], ['redirect', '/old-shed/']]);
	assert.deepEqual(counted(rows), { posts: 1, projects: 3, tags: 1 });
	assert.deepEqual(siteTypes(s, 'Posts').map((t) => [t.id, t.name, t.table]), [['posts', 'Posts', 'posts'], ['projects', 'Projects', 'projects']]);
});

test('a row’s date is the day in the viewer’s time zone, a late-evening post on its own day', () => {
	// 10:53 PM on 2 December in Toronto is already 3 December in UTC.
	const at = '2026-12-03T03:53:00Z';
	assert.equal(rowDate(at, 'en-CA', 'America/Toronto'), 'Dec 2, 2026');
	assert.equal(rowDate(at, 'en-CA', 'UTC'), 'Dec 3, 2026');
	assert.equal(rowDate('', 'en-CA'), '');
});

test('rows sort by date by the moment, whatever offset its text has', () => {
	const rows = siteRows(site([]), [
		post('posts:a', { date: '2026-12-03T03:53:00Z' }),
		post('posts:b', { date: '2026-12-02T23:00:00-05:00' }),
		post('posts:c', { date: '2026-12-02T20:00:00Z' })
	]);
	assert.deepEqual(sortRows(rows, 'date', false).map((r) => r.key), ['posts:b', 'posts:a', 'posts:c']);
});

test('an address typed is the one the engine keeps, told apart ignoring case', () => {
	assert.equal(siteAddress(' about '), '/about/');
	assert.equal(siteAddress('/2026//hello'), '/2026/hello/');
	assert.equal(siteAddress(''), '/');
	assert.ok(sameAddress('About', '/about/'));
	assert.ok(!sameAddress('/about/', '/team/'));
});

test('a redirect to where nothing is published says so', () => {
	const rows = siteRows(site([page('/b/')], { '/a/': '/b/', '/c/': '/d/' }), []);
	assert.deepEqual(rows.filter((r) => r.kind === 'redirect').map((r) => [r.key, r.nowhere]), [['/a/', false], ['/c/', true]]);
});

test('Order sorts Pages by their Order then title, and posts the latest first', () => {
	const s = { ...site([page('/b/', { title: 'Beta', layout: 'layout:b' }), page('/a/', { title: 'Alpha', layout: 'layout:a' })]), drafts: [{ layout: 'layout:z', address: '/z/', title: 'Zed' }] };
	const rows = siteRows(s, [post('posts:a', { date: '2026-01-01' }), post('posts:b', { date: '2026-02-01' })]);
	const pages = (order: Record<string, number>) => sortRows(rows, 'order', false, order).filter((r) => r.kind === 'page').map((r) => r.title);
	assert.deepEqual(pages({}), ['Alpha', 'Beta', 'Zed']);
	assert.deepEqual(pages({ 'layout:z': -1, 'layout:a': 2 }), ['Zed', 'Beta', 'Alpha']);
	assert.deepEqual(sortRows(rows, 'order', false).filter((r) => r.kind === 'post').map((r) => r.key), ['posts:b', 'posts:a']);
});

test('in a site of more than one language, each row is in one, and the lists narrow to one', () => {
	const s: SiteInfo = {
		...site([page('/'), page('/fr/', { language: 'fr' }), page('/fr/tags/chats/', { tag: 'Chats', language: 'fr' })]),
		language: 'en-CA', languages: ['fr'],
		translations: { 'post:posts:b': { language: 'fr', of: 'post:posts:a' }, 'page:layout:d': { language: 'fr', of: '' } },
		drafts: [{ layout: 'layout:d', address: '/fr/about/', title: 'About (fr)', language: 'fr' }]
	};
	const rows = siteRows(s, [post('posts:a'), post('posts:b')]);
	assert.deepEqual(rows.map((r) => [r.key, r.language]), [
		['posts:a', 'en-CA'], ['posts:b', 'fr'], ['/', 'en-CA'], ['/fr/', 'fr'], ['/fr/tags/chats/', 'fr'], ['layout:d', 'fr']
	]);
	assert.deepEqual(narrowed(rows, '', 'pages', 'posts', 'fr').map((r) => r.key), ['/fr/', 'layout:d']);
	assert.deepEqual(narrowed(rows, '', 'posts', 'posts', 'en-CA').map((r) => r.key), ['posts:a']);
	assert.equal(narrowed(rows, '', 'pages').length, 3);
	const of = translationsOf(s, rows, rows.find((r) => r.key === 'posts:b')!);
	assert.deepEqual([of.of, of.others.map((r) => r.key)], ['post:posts:a', ['posts:a']]);
	assert.deepEqual(translationsOf(s, rows, rows[0]).others.map((r) => r.key), ['posts:b']);
});

test('a Move typed without its language’s prefix is previewed with it, and a row’s mark is short', () => {
	const s = { languages: ['fr', 'pt-BR'] } as SiteInfo;
	assert.equal(placedAt(s, 'fr', '/a-propos/'), '/fr/a-propos/');
	assert.equal(placedAt(s, 'fr', 'a-propos'), '/fr/a-propos/');
	assert.equal(placedAt(s, 'fr', '/fr/a-propos/'), '');
	assert.equal(placedAt(s, 'en-CA', '/about/'), '');
	assert.equal(shortTag('en-CA', ['en-CA', 'fr']), 'EN');
	assert.equal(shortTag('pt-BR', ['pt-PT', 'pt-BR']), 'PT-BR');
});

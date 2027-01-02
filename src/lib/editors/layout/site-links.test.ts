/* A widget's links (./site-links.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { linkItems } from './display-items.ts';
import { languagesWord, relative, siteLink, up, versionLinks, type SitePlace } from './site-links.ts';

const place = (at: string): SitePlace => ({ at, links: { 'page:layout:about': '/about/', 'post:posts:1': '/2026/hello/' }, used: new Set() });

test('in the app, a link is only to the web or an email, in a new tab', () => {
	assert.deepEqual(siteLink(' https://example.org/a ', null), { href: 'https://example.org/a', external: true });
	assert.deepEqual(siteLink('mailto:ada@example.org', null), { href: 'mailto:ada@example.org', external: true });
	for (const bad of ['javascript:alert(1)', '/api/files', '../2026/hello/', 'page:layout:about', '']) assert.equal(siteLink(bad, null).href, '');
});

test('a page of the site is linked relative to the page it is on, at any depth', () => {
	assert.equal(up('/'), './');
	assert.equal(up('/2026/hello/'), '../../');
	assert.equal(relative('/', '/about/'), './about/');
	for (const [at, href] of [['/', './about/'], ['/blog/', '../about/'], ['/2026/hello/', '../../about/']]) {
		const p = place(at);
		assert.deepEqual(siteLink('page:layout:about', p), { href, external: false });
		assert.deepEqual([...p.used], ['page:layout:about']);
	}
	assert.equal(siteLink('post:posts:1', place('/about/')).href, '../2026/hello/');
});

test("one not published links nowhere, and is still noted as used", () => {
	const p = place('/');
	assert.equal(siteLink('page:layout:gone', p).href, '');
	assert.ok(p.used.has('page:layout:gone'));
});

test("the site's own addresses are made relative, relative ones kept, the rest refused", () => {
	const p = place('/2026/hello/');
	assert.equal(siteLink('/about/', p).href, '../../about/');
	assert.equal(siteLink('/', p).href, '../../');
	assert.equal(siteLink('../x/', p).href, '../x/');
	assert.equal(siteLink('about/#team', p).href, 'about/#team');
	assert.equal(siteLink('#top', p).href, '#top');
	for (const bad of ['//evil.example/', 'javascript:alert(1)', 'data:text/html,x', 'a b', 'vbscript:x']) assert.equal(siteLink(bad, p).href, '', bad);
});

test("a link list on a published page links the site's pages in the same tab", () => {
	const [about, web] = linkItems([{ label: 'About', link: 'page:layout:about', current: true }, 'https://a.example'], place('/2026/hello/'));
	assert.deepEqual(about, { label: 'About', href: '../../about/', icon: undefined, badge: undefined, external: false, disabled: undefined, current: true });
	assert.equal(web.external, true);
});

test("a Language Switcher links a page's versions from where it is, its own marked, and says it used them", () => {
	const p: SitePlace = { at: '/fr/about/', links: {}, used: new Set(), home: '/fr/', versions: { 'en-CA': '/about/', fr: '/fr/about/' } };
	assert.deepEqual(versionLinks(p), [
		{ tag: 'en-CA', href: '../../about/', current: false },
		{ tag: 'fr', href: '../../fr/about/', current: true }
	]);
	assert.deepEqual([...p.used], ['versions']);
	assert.deepEqual(versionLinks(null), []);
});

test("a Language Switcher is read out in the page's language, whatever JIG's", () => {
	assert.equal(languagesWord('fr-CA'), 'Langues');
	assert.equal(languagesWord('en-CA'), 'Languages');
	assert.equal(languagesWord('zh-Hant-TW'), '語言');
	assert.equal(languagesWord('tlh'), '');
});

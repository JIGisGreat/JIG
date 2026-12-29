/* The Sites editor (docs/editors/sites/README.md): a site's pages and posts in their views, a page
   made unlisted and that undone, and a post written in place and published, drawn by the engine's
   own headless Chromium as Publish Post's are (publish-page.spec.ts). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

async function openSites(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

type Site = { id: string; key: string; posts: string; pages: { address: string; unlisted: boolean }[] };

test('a site’s pages and posts: a page unlisted and undone, a post written and published (F34g)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	const home = (await (await page.request.post('/api/layouts', { data: { type: 'page', name: 'Home', components: [{ id: 't', type: 'text', props: { text: s('Welcome') } }] } })).json()) as { key: string };
	const post = (await (await page.request.post('/api/layouts', {
		data: { type: 'web_template', name: 'Post', parameters: [{ id: 'title', name: 'Title', type: 'string' }, { id: 'hero', name: 'Hero Image', type: 'string' }], components: [
			{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'title' } } },
			{ id: 'h', type: 'image', props: { src: { kind: 'param', param: 'hero' } } }
		] }
	})).json()) as { key: string };
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment', template: post.key } })).json()) as Site;
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: home.key, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;

	const area = await openSites(page);
	const row = area.locator('[data-key="/"]');
	await expect(row).toContainText('Home');
	await expect(row).toContainText('Published');

	// Made unlisted from its right-click, then undone.
	await row.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Make Unlisted', exact: true }).click();
	await expect(row).toContainText('Unlisted');
	expect((await got()).pages[0].unlisted).toBe(true);
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect(row).toContainText('Published');
	expect((await got()).pages[0].unlisted).toBe(false);

	// A new post, in the Posts view, written in place: its title and body sent as typing settles.
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Posts/ }).click();
	await page.getByRole('toolbar', { name: 'Sites header' }).getByRole('button', { name: /New Post/ }).click();
	const title = page.getByRole('textbox', { name: 'Title', exact: true }).first();
	await expect(title).toBeVisible();
	await title.fill('First beans');
	await page.locator('.cm-content').click();
	await page.keyboard.type('The **beans** are up.');
	const records = async () => {
		const res = await page.request.post('/api/database/list', { data: { table: site.posts } });
		return ((await res.json()) as { records: { title: string; body: string; hero_image?: string }[] }).records;
	};
	await expect.poll(async () => (await records())[0]?.body).toBe('The **beans** are up.');
	expect((await records())[0].title).toBe('First beans');

	// The template's other parameter has a field in the sidebar, a picture's by what's bound to it,
	// written to the record's field of its name.
	await expect(page.getByRole('button', { name: 'Choose Hero Image' })).toBeVisible();
	await page.getByRole('textbox', { name: 'Hero Image' }).fill('beans.png');
	await expect.poll(async () => (await records())[0]?.hero_image).toBe('beans.png');
	// Emptied, the field is off the record.
	await page.getByRole('textbox', { name: 'Hero Image' }).fill('');
	await expect.poll(async () => 'hero_image' in (await records())[0]).toBe(false);

	// Published, its page drawn at /<year>/<title>/, and back in the list.
	await area.getByRole('button', { name: 'Publish', exact: true }).click();
	await expect(page.getByText('Published', { exact: true }).first()).toBeVisible();
	await expect.poll(async () => (await got()).pages.map((p) => p.address).sort()).toEqual(['/', `/${new Date().getFullYear()}/first-beans/`]);
	await area.hover();
	await page.keyboard.press('Escape');
	const posted = area.getByRole('option').filter({ hasText: 'First beans' });
	await expect(posted).toContainText('Published');
});

test('with no Page to publish, New Page makes one of the site and opens it in the Layout Editor (F34g)', async ({ page }) => {
	await page.request.post('/api/sites', { data: { name: 'Allotment' } });
	await openSites(page);
	await page.getByRole('toolbar', { name: 'Sites header' }).getByRole('button', { name: 'Page', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Publish a Page…', exact: true }).click();
	const dialog = page.getByRole('dialog', { name: 'Publish a Page' });
	await dialog.getByRole('button', { name: 'New Page', exact: true }).click();
	await expect(page.getByRole('toolbar', { name: 'Layout Editor header' })).toBeVisible();
	const listed = (await (await page.request.get('/api/layouts')).json()) as { layouts: { type: string; name: string }[] };
	expect(listed.layouts.filter((l) => l.type === 'page').map((l) => l.name)).toEqual(['Page']);
	const sites = (await (await page.request.get('/api/sites')).json()) as { sites: { drafts: { title: string; address: string }[] }[] };
	// The site's first Page, with nothing at its home, is its home.
	expect(sites.sites[0].drafts).toEqual([expect.objectContaining({ title: 'Page', address: '/' })]);
});

test('Settings’ Source Code Link ends the site’s pages with a link to JIG’s source (H138)', async ({ page }) => {
	const home = (await (await page.request.post('/api/layouts', { data: { type: 'page', name: 'Home' } })).json()) as { key: string };
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as Site & { folder: string; source_link: boolean };
	await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: home.key, address: '/' } });
	const area = await openSites(page);
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Settings/ }).click();
	await area.getByRole('tablist', { name: 'Site Settings tabs' }).getByRole('tab', { name: 'Sharing' }).click();
	const link = area.getByRole('checkbox', { name: 'Source Code Link' });
	await expect(link).not.toBeChecked();
	await area.getByText('Source Code Link', { exact: true }).click();
	await expect(link).toBeChecked();
	const { source } = (await (await page.request.get('/api/system')).json()) as { source: string };
	const drawn = async () => (await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}/index.html`)}`)).text();
	await expect.poll(drawn).toContain(`<a href="${source}" rel="noopener">Source code</a>`);
});

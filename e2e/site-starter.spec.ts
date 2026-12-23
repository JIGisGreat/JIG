/* A site started from Simple Site (E134, docs/library/sites/a-site.md#starters): New Simple Site in
   the Sites editor's empty view makes a site with the starter's templates as its own, named for it,
   and its sample Home, About and post as drafts, undone and redone together; published, they're
   drawn through its templates, read back from the site's folder as the public server would serve
   it (site-links.spec.ts), the index giving each post's date. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; key: string; name: string; posts: string; folder: string; page_template: string; template: string; index_template: string; drafts: { layout: string; address: string; title: string }[] };
type Layout = { key: string; name: string; type: string; template?: string | null };

async function served(page: Page, folder: string) {
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

test('New Simple Site starts a site with sample drafts that publish through its templates (E134)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await area.getByRole('button', { name: 'New Simple Site', exact: true }).click();
	// Its name asked first, which the site and its templates are given.
	const asked = page.getByRole('dialog', { name: 'New Simple Site' });
	await asked.getByRole('textbox', { name: 'Name' }).fill('Garden Notes');
	await asked.getByRole('button', { name: 'Create', exact: true }).click();

	// The site, its templates the starter's, named for it.
	const sites = async () => ((await (await page.request.get('/api/sites')).json()) as { sites: Site[] }).sites;
	const layouts = async () => ((await (await page.request.get('/api/layouts')).json()) as { layouts: Layout[] }).layouts;
	const records = async (table: string) => ((await (await page.request.post('/api/database/list', { data: { table } })).json()) as { records?: { id: string; title: string; status: string }[] }).records ?? [];
	await expect.poll(async () => (await sites()).length).toBe(1);
	const [site] = await sites();
	expect([site.page_template, site.template, site.index_template]).toEqual(['layout:simple-page-template', 'layout:simple-post-template', 'layout:simple-posts-index']);
	expect(site.name).toBe('Garden Notes');
	expect((await layouts()).find((l) => l.key === 'layout:simple-site-template')?.name).toBe('Garden Notes Site Template');

	// Its samples: Home and About, drafts in different templates, and a draft post.
	const drafts = Object.fromEntries(site.drafts.map((d) => [d.title, d]));
	expect([drafts.Home?.address, drafts.About?.address]).toEqual(['/', '/about/']);
	const about = (await layouts()).find((l) => l.key === drafts.About.layout);
	expect(about?.template).toBe('layout:simple-side-page-template');
	expect((await layouts()).find((l) => l.key === drafts.Home.layout)?.template ?? null).toBeNull();
	await expect(area.getByRole('option').filter({ hasText: 'About' })).toContainText('Draft');
	await expect(area.getByRole('option').filter({ hasText: 'Home' })).toContainText('Draft');
	const [post] = await records(site.posts);
	expect([post?.title, post?.status]).toEqual(['A Sample Post', 'draft']);

	// Undone, the site goes with its samples; redone, they're back.
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await sites()).length).toBe(0);
	await expect.poll(async () => (await layouts()).filter((l) => l.type === 'page').length).toBe(0);
	await expect.poll(async () => (await records(site.posts)).length).toBe(0);
	await area.hover();
	await page.keyboard.press('Control+Shift+z');
	await expect.poll(async () => (await sites())[0]?.drafts.length).toBe(2);
	await expect.poll(async () => (await records(site.posts)).length).toBe(1);
	await expect.poll(async () => (await layouts()).find((l) => l.key === drafts.About.layout)?.template).toBe('layout:simple-side-page-template');

	// Templates lists them by their whole names in half the window.
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Templates/ }).click();
	await expect(area.getByRole('option').filter({ hasText: `${site.name} Post Template` })).toBeVisible();

	// Published: the post, then Home and About.
	const posted = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: post.id } });
	expect(posted.ok(), await posted.text()).toBe(true);
	const { address } = (await posted.json()) as { address: string };
	for (const d of [drafts.Home, drafts.About]) {
		const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: d.layout, address: d.address } });
		expect(done.ok(), await done.text()).toBe(true);
	}
	await served(page, site.folder);

	// The post: the header's name and menu, its title, tag and body, and the footer.
	await page.goto(`http://site.test${address}`);
	await expect(page.locator('body')).toContainText(site.name);
	await expect(page.getByText('A Sample Post', { exact: true })).toBeVisible();
	await expect(page.getByText('sample', { exact: true })).toBeVisible();
	await expect(page.locator('strong', { hasText: 'Content' })).toBeVisible();
	await expect(page.getByText('Made with JIG', { exact: true })).toBeVisible();

	// Home: its welcome, and its Latest list given the post.
	await page.goto('http://site.test/');
	await expect(page.getByText(`Welcome to ${site.name}`, { exact: true })).toBeVisible();
	await expect(page.getByRole('link', { name: 'A Sample Post' })).toBeVisible();

	// About, in the Side Page Template, published last: the menu has every page, Home's link
	// taking it home.
	await page.goto('http://site.test/about/');
	await expect(page.getByText('Your picture here', { exact: true })).toBeVisible();
	await expect(page.getByRole('link', { name: 'Posts', exact: true })).toBeVisible();
	await page.getByRole('link', { name: 'Home', exact: true }).click();
	await expect(page).toHaveURL('http://site.test/');

	// The index, drawn as the spread settles: each post's title, linked, beside its date.
	const day = ((await (await page.request.get(`/api/sites/${site.id}/posts`)).json()) as { posts: { date: string }[] }).posts[0].date.slice(0, 10);
	await expect.poll(async () => (await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}/posts/index.html`)}`)).ok(), { timeout: 15_000 }).toBe(true);
	await page.goto('http://site.test/posts/');
	await expect(page.getByRole('link', { name: 'A Sample Post' })).toBeVisible();
	await expect(page.getByText(day, { exact: true })).toBeVisible();
});

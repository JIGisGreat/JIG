/* Posts anywhere, light and dark sites, and Delete Tag
   (docs/library/sites/building-a-site.md#posts-lists,
   docs/library/sites/publishing-basics.md#light-and-dark, docs/library/sites/posts.md#tags): a Link
   List in a Simple Site's About sidebar set to the five newest posts tagged News, shown in the
   Layout Editor's canvas and on the published page, and drawn again when another is published; a
   site on both sides drawn dark for a dark system and light otherwise, its Theme Switch switching
   and remembering; and a tag deleted from the Tags view and put back by undo. The site is read back
   from its folder, as the public server would serve it (site-look.spec.ts). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; key: string; posts: string; folder: string; drafts: { layout: string; title: string }[] };

const s = (value: unknown) => ({ kind: 'static', value });

/** The site's folder served at http://site.test/. */
async function served(page: Page, folder: string): Promise<void> {
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

async function site(page: Page, data: Record<string, unknown>): Promise<Site> {
	const res = await page.request.post('/api/sites', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return (await res.json()) as Site;
}

/** A post published in the site, dated `day`. */
async function posted(page: Page, st: Site, title: string, day: string, tags: string[]): Promise<void> {
	const record = await page.request.post('/api/database/records', { data: { table: st.posts, data: { title, tags, date: { $datetime: `${day}T00:00:00Z` } } } });
	const rid = ((await record.json()) as { id: string }).id;
	const done = await page.request.post(`/api/sites/${st.id}/posts/publish`, { data: { post: rid } });
	expect(done.ok(), await done.text()).toBe(true);
}

/** The layout named shown in a Layout Editor in the node editor's area. */
async function inEditor(page: Page, name: string): Promise<void> {
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name, exact: true }).click();
}

const raw = async (page: Page, folder: string, at: string) => (await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${at}index.html`)}`)).text();

test('a Link List in a page’s sidebar lists the newest posts tagged News, in the canvas and published, and follows them', async ({ page }) => {
	await openLayout(page);
	const st = await site(page, { name: 'News Site', starter: 'simple' });
	await posted(page, st, 'First News', '2026-01-01', ['News']);
	await posted(page, st, 'About Cats', '2026-01-10', ['Cats']);
	await posted(page, st, 'Second News', '2026-02-01', ['news']);

	// About's Side holds a Link List set to the five newest posts tagged News.
	const about = st.drafts.find((d) => d.title === 'About')!.layout;
	const id = about.slice(about.indexOf(':') + 1);
	const doc = (await (await page.request.get(`/api/layouts/${id}`)).json()) as { components: unknown[] };
	const news = { id: 'news', type: 'linklist', parent: null, slot: 'Side', props: { source: s('posts'), posts_tag: s('News'), posts_count: s(5) }, on: {} };
	const put = await page.request.patch(`/api/layouts/${id}`, { data: { components: [...doc.components, news] } });
	expect(put.ok(), await put.text()).toBe(true);

	// The canvas shows the site's real posts, newest first, and not the one without the tag.
	await inEditor(page, 'About');
	const list = page.locator('[data-wc="news"]');
	await expect(list).toContainText('Second News');
	await expect(list).toContainText('First News');
	await expect(list).not.toContainText('About Cats');

	// Published, the page lists them; another News post draws it again.
	const done = await page.request.post(`/api/sites/${st.id}/pages`, { data: { layout: about, address: '/about/' } });
	expect(done.ok(), await done.text()).toBe(true);
	await served(page, st.folder);
	await posted(page, st, 'Third News', '2026-03-01', ['News']);
	await expect.poll(async () => raw(page, st.folder, '/about/'), { timeout: 30_000 }).toContain('Third News');
	await expect(list).toContainText('Third News');
	await page.goto('http://site.test/about/');
	const links = page.locator('[data-wc="news"] a');
	await expect(links).toHaveText(['Third News', 'Second News', 'First News']);
	await expect(links.first()).toHaveAttribute('href', '../2026/third-news/');
});

test('a site on both sides follows the reader’s system, and its Theme Switch switches and remembers', async ({ page }) => {
	await openLayout(page);
	const st = await site(page, { name: 'Two Sides', side: 'both' });
	const made = await page.request.post('/api/layouts', {
		data: { type: 'page', name: 'Sided', components: [{ id: 'switch', type: 'themeswitch', props: {} }, { id: 't', type: 'text', props: { text: s('Hello') } }] }
	});
	const key = ((await made.json()) as { key: string }).key;
	const done = await page.request.post(`/api/sites/${st.id}/pages`, { data: { layout: key, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);

	// The canvas shows its light side, and View's Dark Side its dark one.
	await inEditor(page, 'Sided');
	const sheet = page.locator('.fs-look');
	await expect.poll(() => sheet.evaluate((el) => getComputedStyle(el).colorScheme)).toBe('light');
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Dark Side' }).click();
	await expect.poll(() => sheet.evaluate((el) => getComputedStyle(el).colorScheme)).toBe('dark');

	await served(page, st.folder);
	const scheme = () => page.locator('.pub').evaluate((el) => getComputedStyle(el).colorScheme);
	const ground = () => page.locator('.pub').evaluate((el) => getComputedStyle(el).backgroundColor);
	await page.emulateMedia({ colorScheme: 'light' });
	await page.goto('http://site.test/');
	await expect(page.getByText('Hello')).toBeVisible();
	expect(await scheme()).toBe('light');
	const light = await ground();
	await page.emulateMedia({ colorScheme: 'dark' });
	await expect.poll(scheme).toBe('dark');
	const dark = await ground();
	expect(dark).not.toBe(light);

	// The switch, on a dark system, shows the light side, and the choice outlasts a reload.
	await page.locator('[data-jig-sides] button').click();
	await expect.poll(scheme).toBe('light');
	await page.reload();
	await expect(page.getByText('Hello')).toBeVisible();
	expect(await scheme()).toBe('light');
	expect(await page.evaluate(() => document.documentElement.dataset.side)).toBe('light');
	await page.locator('[data-jig-sides] button').click();
	await expect.poll(scheme).toBe('dark');
});

test('Delete Tag takes a tag off its posts and out of the Tags view, and undo puts it back', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await area.getByRole('button', { name: 'New Simple Site', exact: true }).click();
	await page.getByRole('dialog', { name: 'New Simple Site' }).getByRole('button', { name: 'Create', exact: true }).click();
	const first = async () => ((await (await page.request.get('/api/sites')).json()) as { sites: Site[] }).sites[0];
	await expect.poll(async () => (await first())?.drafts.length).toBe(2);
	const st = await first();
	const tags = async () => ((await (await page.request.get(`/api/sites/${st.id}/posts`)).json()) as { posts: { tags?: string[] }[] }).posts[0]?.tags ?? [];

	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Tags/ }).click();
	const row = area.getByRole('option').filter({ hasText: 'sample' });
	await row.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Tag…' }).click();
	const asked = page.getByRole('dialog', { name: 'Delete the tag “sample”?' });
	await expect(asked).toContainText('taken off 1 post');
	await asked.getByRole('button', { name: 'Delete Tag', exact: true }).click();
	await expect(row).toHaveCount(0);
	await expect.poll(tags).toEqual([]);

	await area.hover();
	await page.keyboard.press('Control+z');
	await expect.poll(tags).toEqual(['sample']);
	await expect(row).toBeVisible();
});

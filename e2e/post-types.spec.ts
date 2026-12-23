/* A site's post types and tags' own templates (E133, docs/library/sites/posts.md#post-types): a
   second post type made in Settings with its own templates, a post of it written and published at
   its address, its index page listing it, a tag's own Tag Page Template applied, both viewed as a
   reader would, drawn by the engine's headless Chromium; and a site from before read up. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Published = { address: string; layout: string; post: string; post_type?: string; index?: string; tag: string };
type Site = { id: string; key: string; posts: string; folder: string; post_types: { id: string; table: string; template: string | null; index_template: string | null }[]; tag_templates: { tag: string; template: string | null }[]; index_address: string; pages: Published[] };

const SHOTS = process.env.E133_SHOTS;
const s = (value: string) => ({ kind: 'static', value });

async function template(page: Page, name: string, params: string[], text: (p: Record<string, string>) => unknown[]): Promise<string> {
	const ids = Object.fromEntries(params.map((p) => [p, p.toLowerCase().replace(/ /g, '_')]));
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'web_template', name,
			parameters: params.map((p) => ({ id: ids[p], name: p, type: p === 'Posts' || p === 'Latest' ? 'json' : 'string', default: p === 'Posts' || p === 'Latest' ? [] : '' })),
			components: text(ids)
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	return ((await made.json()) as { key: string }).key;
}

async function openSites(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

/** A site's folder served at http://site.test, as the public server would. */
async function served(page: Page, folder: string) {
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const file = `${folder}${path.endsWith('/') ? `${path}index.html` : path}`;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(file)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

test('a second post type with its own template and index, and a tag’s own template (E133)', async ({ page }) => {
	const heading = (p: Record<string, string>, key: string) => ({ id: 'h', type: 'text', props: { text: { kind: 'param', param: p[key] }, size: s('xl') } });
	const post = await template(page, 'Post', ['Title'], (p) => [heading(p, 'Title')]);
	const project = await template(page, 'Project', ['Title', 'Body'], (p) => [heading(p, 'Title'), { id: 'b', type: 'markdown', props: { text: { kind: 'param', param: p.Body } } }]);
	await template(page, 'Index', ['Type', 'Posts'], (p) => [heading(p, 'Type'), { id: 'l', type: 'linklist', props: { items: { kind: 'param', param: p.Posts } } }]);
	const news = await template(page, 'News Tag', ['Tag', 'Posts'], (p) => [heading(p, 'Tag'), { id: 'l', type: 'linklist', props: { items: { kind: 'param', param: p.Posts } } }]);
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Studio', template: post } })).json()) as Site;
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;

	const area = await openSites(page);
	const views = page.getByRole('tablist', { name: 'Views' });
	const header = page.getByRole('toolbar', { name: 'Sites header' });

	// Settings: a post type added, named Projects, its Post and Index Templates chosen.
	await views.getByRole('tab', { name: /^Settings/ }).click();
	await area.getByRole('tablist', { name: 'Site Settings tabs' }).getByRole('tab', { name: 'Posts' }).click();
	// Add Post Type asks for the name; Cancel adds nothing.
	await area.getByRole('button', { name: 'Add Post Type' }).click();
	const dialog = page.getByRole('dialog', { name: 'Add Post Type' });
	await expect(dialog).toBeVisible();
	if (SHOTS) await page.screenshot({ path: `${SHOTS}/add-post-type-dialog.png` });
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toBeHidden();
	expect((await got()).post_types).toEqual([]);
	await area.getByRole('button', { name: 'Add Post Type' }).click();
	await dialog.getByRole('textbox', { name: 'Name' }).fill('Projects');
	await dialog.getByRole('button', { name: 'Add', exact: true }).click();
	await expect(dialog).toBeHidden();
	const projects = area.getByRole('group', { name: 'Projects' });
	await expect(projects.getByRole('textbox', { name: 'Table' })).toHaveValue('projects');
	await projects.getByRole('combobox', { name: /^Post Template/ }).click();
	await page.getByRole('listbox', { name: 'Post Template' }).getByRole('option', { name: 'Project', exact: true }).click();
	await expect.poll(async () => (await got()).post_types[0]?.template).toBe(project);
	await area.getByRole('group', { name: 'Projects' }).getByRole('combobox', { name: /^Index Template/ }).click();
	await page.getByRole('listbox', { name: 'Index Template' }).getByRole('option', { name: 'Index', exact: true }).click();
	await expect.poll(async () => !!(await got()).post_types[0]?.index_template).toBe(true);
	// A name whose id a type has already, or the reserved all, is refused in the dialog.
	await area.getByRole('button', { name: 'Add Post Type' }).click();
	await dialog.getByRole('textbox', { name: 'Name' }).fill('projects');
	await expect(dialog).toContainText('There’s a post type of that name already');
	await expect(dialog.getByRole('button', { name: 'Add', exact: true })).toBeDisabled();
	if (SHOTS) await page.screenshot({ path: `${SHOTS}/add-post-type-refused.png` });
	await dialog.getByRole('textbox', { name: 'Name' }).fill('All');
	await expect(dialog.getByRole('button', { name: 'Add', exact: true })).toBeDisabled();
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	expect((await got()).post_types.length).toBe(1);
	// A tag's own Tag Page Template.
	const tag = area.getByRole('textbox', { name: 'Add a Tag' });
	await tag.fill('news');
	await tag.press('Enter');
	await area.getByRole('group', { name: 'news' }).getByRole('combobox', { name: /^Tag Page Template/ }).click();
	await page.getByRole('listbox', { name: 'Tag Page Template' }).getByRole('option', { name: 'News Tag', exact: true }).click();
	await expect.poll(async () => (await got()).tag_templates.map((x) => [x.tag, x.template])).toEqual([['news', news]]);
	if (SHOTS) await area.getByRole('group', { name: 'Projects' }).scrollIntoViewIfNeeded().then(() => page.screenshot({ path: `${SHOTS}/settings-post-types.png` }));

	// Projects is a list of its own under Posts: a post written there and published at its address.
	await views.getByRole('tab', { name: /^Projects/ }).click();
	await header.getByRole('button', { name: 'New in Projects', exact: true }).click();
	await page.getByRole('textbox', { name: 'Title', exact: true }).first().fill('Garden Shed');
	const records = async () => ((await (await page.request.post('/api/database/list', { data: { table: 'projects' } })).json()) as { records: { title: string }[] }).records;
	await expect.poll(async () => (await records())[0]?.title).toBe('Garden Shed');
	await area.getByRole('button', { name: 'Publish', exact: true }).click();
	await expect.poll(async () => (await got()).pages.filter((p) => p.post).map((p) => [p.address, p.post_type, p.layout])).toEqual([['/projects/garden-shed/', 'projects', project]]);
	await expect.poll(async () => (await got()).pages.find((p) => p.index === 'projects')?.address).toBe('/projects/');
	await area.getByRole('button', { name: 'All Pages', exact: true }).click();
	await expect(area.locator('[data-key="/projects/"]')).toContainText('Published');
	await expect(views.getByRole('tab', { name: /^Projects/ })).toContainText('2');
	if (SHOTS) await page.screenshot({ path: `${SHOTS}/posts-view-with-types.png` });

	// A post with the tag news, published; its tag page is drawn in the tag's own template.
	const record = await page.request.post('/api/database/records', { data: { table: site.posts, data: { title: 'Open Day', tags: ['news'], date: { $datetime: '2026-11-01T00:00:00Z' } } } });
	const rid = ((await record.json()) as { id: string }).id;
	expect((await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: rid } })).ok()).toBe(true);
	await expect.poll(async () => (await got()).pages.find((p) => p.tag)?.layout).toBe(news);
	await views.getByRole('tab', { name: /^Tags/ }).click();
	await area.getByRole('option').filter({ hasText: '/tags/news/' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByRole('combobox', { name: /^Tag Page Template/ })).toContainText('News Tag');
	if (SHOTS) await page.screenshot({ path: `${SHOTS}/tag-template-choice.png` });

	// With the site's address, every page's head names its own feed and the feed of every type's posts.
	expect((await page.request.patch(`/api/sites/${site.id}`, { data: { address: 'http://site.test' } })).ok()).toBe(true);
	// As a reader sees them: the project, and the index listing it.
	await served(page, site.folder);
	await expect.poll(async () => (await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}/projects/garden-shed/index.html`)}`)).text()).toContain('feeds/all.xml');
	await page.goto('http://site.test/projects/garden-shed/');
	await expect(page).toHaveTitle('Garden Shed · Studio');
	await expect(page.locator('link[rel=alternate][type="application/atom+xml"]')).toHaveCount(2);
	await expect(page.locator('link[title="Studio · Everything"]')).toHaveAttribute('href', 'http://site.test/feeds/all.xml');
	await expect(page.locator('link[title="Projects · Studio"]')).toHaveAttribute('href', 'http://site.test/feeds/projects.xml');
	expect((await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}/feeds/all.xml`)}`)).ok()).toBe(true);
	if (SHOTS) await page.screenshot({ path: `${SHOTS}/published-entry.png` });
	await page.goto('http://site.test/projects/');
	await expect(page.getByText('Projects', { exact: true })).toBeVisible();
	await page.getByRole('link', { name: 'Garden Shed' }).click();
	await expect(page).toHaveURL('http://site.test/projects/garden-shed/');
	if (SHOTS) {
		await page.goto('http://site.test/projects/');
		await page.screenshot({ path: `${SHOTS}/published-index.png` });
	}
});

test('a site from before post types is read up with Posts alone (E133)', async ({ page }) => {
	const post = await template(page, 'Post', ['Title'], (p) => [{ id: 'h', type: 'text', props: { text: { kind: 'param', param: p.Title } } }]);
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Old Blog', template: post } })).json()) as Site;
	// Written back as format 3 had it, without what format 4 added.
	const file = site.folder.replace(/public\/[^/]+$/, `sites/${site.id}.json`);
	const read = (await (await page.request.get(`/api/files/text?path=${encodeURIComponent(file)}`)).json()) as { text: string };
	const doc = JSON.parse(read.text) as Record<string, unknown>;
	for (const k of ['post_types', 'tag_templates', 'index_template', 'index_address']) delete doc[k];
	const wrote = await page.request.put('/api/files/text', { data: { path: file, text: JSON.stringify({ ...doc, version: 3 }), overwrite: true } });
	expect(wrote.ok(), await wrote.text()).toBe(true);
	const got = (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;
	expect([got.post_types, got.tag_templates, got.index_address]).toEqual([[], [], '/posts/']);

	const area = await openSites(page);
	const views = page.getByRole('tablist', { name: 'Views' });
	await expect(views.getByRole('tab')).toHaveText([/Pages/, /Posts/, /Tags/, /Templates/, /Settings/]);
	await views.getByRole('tab', { name: /^Posts/ }).click();
	await page.getByRole('toolbar', { name: 'Sites header' }).getByRole('button', { name: 'New Post', exact: true }).click();
	await page.getByRole('textbox', { name: 'Title', exact: true }).first().fill('Still Here');
	await expect.poll(async () => ((await (await page.request.post('/api/database/list', { data: { table: site.posts } })).json()) as { records: { title: string }[] }).records[0]?.title).toBe('Still Here');
	await area.getByRole('button', { name: 'Publish', exact: true }).click();
	await expect.poll(async () => ((await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site).pages.map((p) => p.address)).toEqual([expect.stringMatching(/^\/\d{4}\/still-here\/$/)]);
});

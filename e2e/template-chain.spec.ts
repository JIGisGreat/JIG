/* Templates in templates (E140, docs/library/sites/building-a-site.md#templates-in-templates): a
   Site Template holds the header widget, the footer and the Content slot once; a Page Template and
   a Post Template are drawn in it, and a Page in the Page Template. The Layout Editor draws the
   Page through both, every outer level locked, and opens an outer one from the bar; the Templates
   view names each one's chain; both publish through the chain; and a loop is refused. Screenshots
   go to `.scratch/e140/` when `E140_SHOTS` is set. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const text = (id: string, words: string, more: Record<string, unknown> = {}) => ({ id, type: 'text', props: { text: s(words) }, ...more });
const slot = (id = 'slot') => ({ id, type: 'slot', props: { name: s('Content') } });
const shots = process.env.E140_SHOTS ? '.scratch/e140' : '';

async function made(page: Page, data: Record<string, unknown>): Promise<string> {
	const res = await page.request.post('/api/layouts', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

/** The site's folder served at http://site.test/, as the public server would. */
async function served(page: Page, folder: string) {
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

/** A Site Template (a header widget, a Content slot, a footer), a Page Template and a Post
    Template in it, and a Page in the Page Template. */
async function chain(page: Page) {
	const header = await made(page, { type: 'widget', name: 'Header', components: [text('h', 'Garden header')] });
	const site = await made(page, {
		type: 'web_template',
		name: 'Site Template',
		components: [{ id: 'head', type: 'widget', widget: header }, slot(), text('foot', 'Garden footer')]
	});
	const pages = await made(page, { type: 'web_template', name: 'Page Template', template: site, components: [text('pf', 'Page frame'), slot()] });
	const posts = await made(page, { type: 'web_template', name: 'Post Template', template: site, components: [text('po', 'Post frame'), slot()] });
	const about = await made(page, { type: 'page', name: 'About', template: pages, components: [text('own', 'About the garden')] });
	return { site, pages, posts, about };
}

async function openLayoutEditor(page: Page, name: string) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name, exact: true }).click();
}

test('a Page drawn through two templates, an outer one opened from it, both published (E140)', async ({ page }) => {
	const t = await chain(page);
	await openLayoutEditor(page, 'About');
	await expect(page.getByText('Drawn in its template, “Page Template”')).toBeVisible();
	const canvas = page.locator('.sc-page');
	await expect(canvas.getByText('Garden header')).toBeVisible();
	await expect(canvas.getByText('Page frame')).toBeVisible();
	await expect(canvas.getByText('Garden footer')).toBeVisible();
	// Both levels are locked and dimmed; only the Page's own, in the innermost slot, is picked.
	expect(await canvas.locator('[data-wc="pf"]').evaluate((el) => Number(getComputedStyle(el).opacity))).toBeLessThan(1);
	expect(await canvas.locator('[data-wc="foot"]').evaluate((el) => Number(getComputedStyle(el).opacity))).toBeLessThan(1);
	const own = canvas.locator('.sc-own [data-wc="own"]');
	await own.click();
	await expect(own).toHaveClass(/is-selected/);
	if (shots) await page.screenshot({ path: `${shots}/page-in-two-level-chain.png` });

	// The bar opens the outer level; that one is drawn alone, with its slot.
	await page.getByRole('button', { name: 'in “Site Template”' }).click();
	const name = page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('textbox', { name: 'Layout name' });
	await expect(name).toHaveValue('Site Template');

	// The Templates view names each one's chain.
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Garden', page_template: t.pages, template: t.posts } })).json()) as { id: string; folder: string; posts: string };
	await page.getByRole('button', { name: 'Editor type: Layout Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Templates/ }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area.locator(`[data-key="${t.posts}"]`)).toContainText('Site Template');
	await expect(area.locator(`[data-key="${t.site}"]`)).toContainText('2 templates are drawn in it');
	if (shots) await page.screenshot({ path: `${shots}/templates-view-chains.png` });

	// Published: the Page through both levels, the post through the Post Template and the Site's.
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: t.about, address: '/about/' } });
	expect(done.ok(), await done.text()).toBe(true);
	const record = await page.request.post('/api/database/records', { data: { table: site.posts, data: { title: 'Beans', body: 'The **beans** are up' } } });
	const id = ((await record.json()) as { id: string }).id;
	const post = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: id } });
	expect(post.ok(), await post.text()).toBe(true);
	const at = ((await post.json()) as { address: string }).address;
	await served(page, site.folder);
	const order = async (address: string, ...words: string[]) => {
		await page.goto(`http://site.test${address}`);
		const all = await page.locator('.pub').innerText();
		const places = words.map((w) => all.indexOf(w));
		expect(places.every((p) => p >= 0), `${words.join(', ')} in ${all}`).toBe(true);
		expect([...places].sort((a, b) => a - b)).toEqual(places);
	};
	await order('/about/', 'Garden header', 'Page frame', 'About the garden', 'Garden footer');
	await order(at, 'Garden header', 'Post frame', 'beans are up', 'Garden footer');
	if (shots) await page.screenshot({ path: `${shots}/published-post-through-chain.png`, fullPage: true });
});

test('a template drawn in one drawn in it, or one with no slot, is refused and not offered (E140)', async ({ page }) => {
	const t = await chain(page);
	const refused = await page.request.patch(`/api/layouts/${t.site.replace('layout:', '')}`, { data: { template: t.pages } });
	expect(refused.status()).toBe(400);
	expect(await refused.text()).toContain('would be drawn in itself');
	// A template with no slot can't be a parent either.
	const bare = await made(page, { type: 'web_template', name: 'Bare', components: [text('b', 'Nothing to fill')] });
	const slotless = await page.request.patch(`/api/layouts/${t.site.replace('layout:', '')}`, { data: { template: bare } });
	expect(slotless.status()).toBe(400);
	expect(await slotless.text()).toContain('no slot to be drawn in');

	await openLayoutEditor(page, 'Site Template');
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	const picker = page.getByRole('combobox', { name: /^Drawn In/ });
	await expect(picker).toHaveText(/None/);
	await picker.click();
	await expect(page.getByRole('option', { name: 'Page Template (drawn in this one)' })).toBeDisabled();
	await expect(page.getByRole('option', { name: 'Bare (has no slot)' })).toBeDisabled();
	if (shots) {
		await page.waitForTimeout(400); // the list's opening, for the picture
		await page.screenshot({ path: `${shots}/template-parent-picker.png` });
	}
});

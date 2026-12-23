/* Web templates with named slots (E123, docs/library/sites/building-a-site.md#slots): a Page given
   a template is drawn in the Layout Editor with the template locked around it and its slot
   editable, and published as the template filled, header, slot and footer; a post in a slotted
   template publishes its Body in the Content slot. The site is read back from its folder, as the
   publish page's spec reads it. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const text = (id: string, words: string, more: Record<string, unknown> = {}) => ({ id, type: 'text', props: { text: s(words) }, ...more });

async function made(page: Page, data: Record<string, unknown>): Promise<string> {
	const res = await page.request.post('/api/layouts', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

/** A Web Template with a header, a Content slot and a footer. */
const frame = (page: Page) => made(page, {
	type: 'web_template',
	name: 'Frame',
	components: [text('head', 'Allotment header'), { id: 'slot', type: 'slot', props: { name: s('Content') } }, text('foot', 'Allotment footer')]
});

/** The site's folder served at http://site.test/, as the public server would. */
async function served(page: Page, folder: string) {
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

test('a Page in its template: the template locked, its slot editable, published filled (E123)', async ({ page }) => {
	const template = await frame(page);
	const home = await made(page, { type: 'page', name: 'Home', template, components: [text('own', 'Welcome to the plot')] });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Home', exact: true }).click();
	await expect(page.getByText('Drawn in its template, “Frame”')).toBeVisible();
	const canvas = page.locator('.sc-page');
	await expect(canvas.getByText('Allotment header')).toBeVisible();
	await expect(canvas.getByText('Allotment footer')).toBeVisible();
	// The template's are dimmed and can't be picked; the Page's own, in the slot, can.
	expect(await canvas.locator('[data-wc="head"]').evaluate((el) => Number(getComputedStyle(el).opacity))).toBeLessThan(1);
	await canvas.getByText('Allotment header').click({ force: true });
	await expect(page.getByRole('complementary', { name: 'Sidebar' }).getByText('Click a component, on the canvas or in the toolbar, to select it.')).toBeVisible();
	const own = canvas.locator('[data-slot-fill="content"] [data-wc="own"]');
	await own.click();
	await expect(own).toHaveClass(/is-selected/);
	await expect(page.getByRole('combobox', { name: /^Slot/ })).toHaveText(/Content/);
	// Edit Template opens the template itself.
	await page.getByRole('button', { name: 'Edit Template' }).click();
	await expect(page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('textbox', { name: 'Layout name' })).toHaveValue('Frame');

	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: home, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	await served(page, site.folder);
	await page.goto('http://site.test/');
	const words = await page.locator('.pub').innerText();
	expect(words.indexOf('Allotment header')).toBeGreaterThanOrEqual(0);
	expect(words.indexOf('Allotment header')).toBeLessThan(words.indexOf('Welcome to the plot'));
	expect(words.indexOf('Welcome to the plot')).toBeLessThan(words.indexOf('Allotment footer'));
});

test('a post in a slotted template publishes its Body in the Content slot (E123)', async ({ page }) => {
	const template = await frame(page);
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment', template } })).json()) as { id: string; folder: string; posts: string };
	const record = await page.request.post('/api/database/records', { data: { table: site.posts, data: { title: 'Beans', body: 'The **beans** are up' } } });
	expect(record.ok(), await record.text()).toBe(true);
	const id = ((await record.json()) as { id: string }).id;
	const done = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: id } });
	expect(done.ok(), await done.text()).toBe(true);
	const at = ((await done.json()) as { address: string }).address;
	await served(page, site.folder);
	await page.goto(`http://site.test${at}`);
	const words = await page.locator('.pub').innerText();
	expect(words.indexOf('Allotment header')).toBeLessThan(words.indexOf('The beans are up'));
	expect(words.indexOf('The beans are up')).toBeLessThan(words.indexOf('Allotment footer'));
	await expect(page.locator('.pub strong', { hasText: 'beans' })).toBeVisible();
});

/* List parameters (E135, docs/editors/layout-editor/interface-and-bindings.md#list-parameters): a
   header widget given a List parameter in the Layout tab, its items' fields named there, and a Link
   List bound to it; its items set by hand on the Widget component that shows it in a Site Template,
   and a Page's own List set as its Default, which a Repeat in its Page Template draws; the Page
   published through both templates. Screenshots go to `.scratch/e135/` when `E135_SHOTS` is set. */

import type { Locator, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const slot = () => ({ id: 'slot', type: 'slot', props: { name: s('Content') } });
const shots = process.env.E135_SHOTS ? '.scratch/e135' : '';

async function made(page: Page, data: Record<string, unknown>): Promise<string> {
	const res = await page.request.post('/api/layouts', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

async function layoutOf(page: Page, key: string) {
	return (await (await page.request.get(`/api/layouts/${encodeURIComponent(key)}`)).json()) as {
		parameters: { name: string; type: string; default: unknown; fields?: { name: string; kind: string }[] }[];
		components: { id: string; props: Record<string, { kind: string; param?: string; value?: unknown }>; params?: Record<string, { value?: unknown }> }[];
	};
}

async function open(page: Page, name: string) {
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name, exact: true }).click();
}

/** An item added to a list and its fields typed, `fields` by their labels. */
async function addItem(list: Locator, fields: Record<string, string>) {
	await list.getByRole('button', { name: 'Add Item' }).click();
	for (const [label, value] of Object.entries(fields)) await list.getByRole('textbox', { name: label, exact: true }).fill(value);
}

test('a List parameter set by hand on a widget and a Page, published through two templates (E135)', async ({ page }) => {
	const header = await made(page, { type: 'widget', name: 'Header', components: [{ id: 'menu', type: 'linklist' }] });
	const site = await made(page, { type: 'web_template', name: 'Site Template', components: [{ id: 'head', type: 'widget', widget: header }, slot()] });
	const features = { id: 'features', name: 'Features', type: 'list', default: [] };
	const repeat = { id: 'rep', type: 'repeat', props: { items: { kind: 'param', param: 'features' } }, slot: 'Content' };
	const item = { id: 'feat', type: 'text', parent: 'rep', props: { text: { kind: 'item' } } };
	const pages = await made(page, { type: 'web_template', name: 'Page Template', template: site, parameters: [features], components: [repeat, item, slot()] });
	const home = await made(page, { type: 'page', name: 'Home', template: pages, parameters: [features] });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	const header_bar = page.getByRole('toolbar', { name: 'Layout Editor header' });
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	const save = () => header_bar.getByRole('button', { name: 'Save', exact: true }).click();

	// The widget's List parameter, its items a Label and a Link, made in the Layout tab.
	await open(page, 'Header');
	await sidebar.getByRole('tab', { name: 'Layout', exact: true }).click();
	const tab = page.locator('.wp');
	await tab.getByRole('button', { name: 'Add Parameter' }).click();
	await tab.getByText('Parameter (String)', { exact: true }).click();
	const named = tab.locator('.wp-param').getByRole('textbox', { name: 'Name', exact: true }).first();
	await named.fill('Menu');
	await named.press('Enter');
	await tab.locator('.wp-param').getByRole('combobox', { name: /^Type/ }).click();
	await page.getByRole('option', { name: 'List', exact: true }).click();
	const fields = tab.getByRole('group', { name: 'Item Fields' });
	await fields.getByRole('button', { name: 'Add Item' }).click();
	await fields.getByRole('button', { name: 'Add Item' }).click();
	await fields.getByRole('textbox', { name: 'Name', exact: true }).fill('Link');
	await fields.getByRole('textbox', { name: 'Name', exact: true }).press('Enter');
	await fields.getByRole('combobox', { name: /^Holds/ }).click();
	await page.getByRole('option', { name: 'Link', exact: true }).click();
	await expect(fields.getByRole('option')).toHaveText(['Title (Text)', 'Link (Link)']);
	// The Link List's Items bound to it.
	await page.locator('[data-wc="menu"]').click();
	await sidebar.getByRole('button', { name: 'Where Items comes from' }).click();
	await page.getByRole('menuitem', { name: 'Parameter', exact: true }).click();
	await save();
	await expect.poll(async () => {
		const w = await layoutOf(page, header);
		return [w.parameters[0]?.type, w.parameters[0]?.fields, w.components[0].props.items?.kind];
	}).toEqual(['list', [{ name: 'Title', kind: 'text' }, { name: 'Link', kind: 'link' }], 'param']);

	// Its items set by hand where the Site Template shows it: added, typed and moved.
	await open(page, 'Site Template');
	await page.locator('[data-wc="head"]').click();
	await sidebar.getByRole('tab', { name: 'Component', exact: true }).click();
	const menu = sidebar.getByRole('group', { name: 'Menu' });
	await addItem(menu, { Title: 'About', Link: 'https://example.org/about/' });
	await addItem(menu, { Title: 'Docs', Link: 'https://example.org/docs/' });
	await menu.getByRole('button', { name: 'Move Up' }).click();
	await expect(menu.getByRole('option')).toHaveText(['Docs', 'About']);
	await expect(page.locator('.sc-page, .wv').getByRole('link', { name: 'Docs' }).first()).toBeVisible();
	if (shots) await page.screenshot({ path: `${shots}/widget-list-set-by-hand.png` });
	await save();
	await expect.poll(async () => Object.values((await layoutOf(page, site)).components.find((c) => c.id === 'head')?.params ?? {}).map((b) => b.value)).toEqual([
		[{ Title: 'Docs', Link: 'https://example.org/docs/' }, { Title: 'About', Link: 'https://example.org/about/' }]
	]);

	// The Page's own List, its Default typed: a list of text.
	await open(page, 'Home');
	await sidebar.getByRole('tab', { name: 'Layout', exact: true }).click();
	await tab.getByText('Features (List)', { exact: true }).click();
	const defaults = tab.getByRole('group', { name: 'Default' });
	for (const words of ['Runs on your machine', 'Workflows as tools', 'Nothing hidden']) await addItem(defaults, { Text: words });
	await expect(defaults.getByRole('option')).toHaveCount(3);
	if (shots) await page.screenshot({ path: `${shots}/page-list-default.png` });
	await save();
	expect((await layoutOf(page, home)).parameters[0].default).toEqual(['Runs on your machine', 'Workflows as tools', 'Nothing hidden']);

	// Published through both templates: the header's links as set, the features by Repeat.
	const created = (await (await page.request.post('/api/sites', { data: { name: 'Lists', page_template: pages } })).json()) as { id: string; folder: string };
	// Given nothing, the Page's Default reaches its template by name.
	const done = await page.request.post(`/api/sites/${created.id}/pages`, { data: { layout: home, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${created.folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto('http://site.test/');
	const pub = page.locator('.pub');
	await expect(pub.getByRole('link', { name: 'Docs' })).toHaveAttribute('href', 'https://example.org/docs/');
	const all = await pub.innerText();
	const order = ['Docs', 'About', 'Runs on your machine', 'Workflows as tools', 'Nothing hidden'].map((w) => all.indexOf(w));
	expect(order.every((p) => p >= 0), all).toBe(true);
	expect([...order].sort((a, b) => a - b)).toEqual(order);
	if (shots) await page.screenshot({ path: `${shots}/published-through-chain.png`, fullPage: true });
});

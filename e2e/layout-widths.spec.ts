/* A flowing page's widths and zoom (E128, docs/editors/layout-editor/web-pages.md#widths-and-zoom):
   a Page in its Web Template previewed at a phone's, a tablet's and a desktop's width and zoomed,
   and a Grid with fewer columns on a phone, in the Layout Editor and on the published page read at
   a phone's width (#a-grid-on-a-phone), and a Repeat laid out as a Grid with them. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const card = (id: string, more: Record<string, unknown> = {}) => ({ id, type: 'text', parent: 'grid', props: { text: s(`Card ${id}`), ...more } });

async function made(page: Page, data: Record<string, unknown>): Promise<string> {
	const res = await page.request.post('/api/layouts', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

/** How many columns the grid is drawn in, and how wide the page is in its own pixels. */
const drawn = (page: Page, root: string) => page.locator(root).evaluate((el) => ({
	columns: getComputedStyle(el.querySelector('.wn-grid')!).gridTemplateColumns.split(' ').length,
	width: (el as HTMLElement).offsetWidth
}));

/** How many columns the Repeat's grid is drawn in. */
const repeated = (page: Page, root: string) => page.locator(root).evaluate((el) =>
	getComputedStyle(el.querySelector('.rw--grid')!).gridTemplateColumns.split(' ').length);

test('a Page in its template at a phone’s, a tablet’s and a desktop’s width, zoomed, its grid fewer on a phone (E128)', async ({ page }) => {
	const template = await made(page, {
		type: 'web_template', name: 'Frame',
		components: [{ id: 'head', type: 'text', props: { text: s('Site header') } }, { id: 'slot', type: 'slot', props: { name: s('Content') } }]
	});
	const home = await made(page, {
		type: 'page', name: 'Home', template,
		components: [
			{ id: 'grid', type: 'grid', props: { columns: s(3) } }, card('a', { span_columns: s(2) }), card('b'), card('c'),
			{ id: 'rep', type: 'repeat', props: { items: s([{ n: 'x' }, { n: 'y' }, { n: 'z' }]), direction: s('grid'), columns: s(3) } },
			{ id: 'rt', type: 'text', parent: 'rep', props: { text: { kind: 'item', field: 'n' } } }
		]
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Home', exact: true }).click();
	await expect(page.getByText('Drawn in its template, “Frame”')).toBeVisible();
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	const width = (name: string) => header.getByRole('radio', { name: new RegExp(`^${name}:`) }).locator('..').click();
	const zoom = () => page.locator('.fs-page').evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).a);

	// At the area's width, three columns; at a phone's, one, its span one column too.
	expect((await drawn(page, '.fs-page')).columns).toBe(3);
	expect(await repeated(page, '.fs-page')).toBe(3);
	await width('Phone');
	expect(await drawn(page, '.fs-page')).toEqual({ columns: 1, width: 390 });
	expect(await repeated(page, '.fs-page')).toBe(1);
	expect(await zoom()).toBe(1);
	await width('Tablet');
	expect(await drawn(page, '.fs-page')).toEqual({ columns: 3, width: 820 });
	expect(await repeated(page, '.fs-page')).toBe(3);
	// A desktop's is wider than the view: fitted into it.
	await width('Desktop');
	expect((await drawn(page, '.fs-page')).width).toBe(1280);
	const fitted = await zoom();
	expect(fitted).toBeLessThan(1);
	const sheet = (await page.locator('.fs-sheet').boundingBox())!;
	const view = (await page.locator('.fs').boundingBox())!;
	expect(sheet.width).toBeLessThanOrEqual(view.width);

	// The keys zoom it, Home fits it again; the width is view state, never the layout's.
	// A click beside the sheet takes the focus from the header's choice, as a user's would.
	await page.locator('.fs-stage').click({ position: { x: 4, y: 4 } });
	await page.keyboard.press('1');
	await expect.poll(zoom).toBe(1);
	await page.keyboard.press('-');
	await expect.poll(zoom).toBeCloseTo(0.8);
	await page.keyboard.press('Home');
	await expect.poll(zoom).toBeCloseTo(fitted);
	await page.getByRole('toolbar', { name: 'Page view controls' }).getByRole('button', { name: 'Zoom In' }).click();
	await expect.poll(zoom).toBeCloseTo(fitted * 1.25);
	const saved = await (await page.request.get(`/api/layouts/${home.slice(7)}`)).json();
	expect(JSON.stringify(saved)).not.toContain('desktop');

	// Published and read at a phone's width, its grid is one column, as the editor drew it.
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Plot' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: home, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.setViewportSize({ width: 390, height: 800 });
	await page.goto('http://site.test/');
	await expect(page.getByText('Card a')).toBeVisible();
	expect((await drawn(page, '.pub')).columns).toBe(1);
	expect(await repeated(page, '.pub')).toBe(1);
	await page.setViewportSize({ width: 1000, height: 800 });
	await expect.poll(async () => (await drawn(page, '.pub')).columns).toBe(3);
	expect(await repeated(page, '.pub')).toBe(3);
});

/* Placing and flowing in the Layout Editor (docs/editors/layout-editor/pages.md#placing-on-a-page,
   E89a): a click on empty space, Esc and Alt+A select nothing, so Add puts the next on the page
   itself; a page that flows grows with what's on it, a Height of Fill no shorter than what's in it
   there, published and on a dashboard; and any component on a fixed-size page is placed or flows,
   switching either way as one undo step. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

async function showLayout(page: Page, name: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name }).click();
	await expect(page.locator('.pc-page, .fs-page').first()).toBeVisible();
}

/** Add a Badge from the header's Add menu. */
async function addBadge(page: Page): Promise<void> {
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Add', exact: true }).click();
	await page.keyboard.type('badge');
	await page.getByRole('menuitem', { name: /^Badge.*Display/ }).click();
}

const inCard = (page: Page) => page.locator('[data-wc="k"] .wn--badge');
const onPage = (page: Page) => page.locator('.pc-page > .pc-box > .wn--badge, .pc-page > .pc-flow > .pc-item > .wn--badge');

test('a click on empty space, Esc and Alt+A select nothing, so Add adds on the page (E89a)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: { type: 'page', name: 'Holder', page: { w: 600, h: 400 }, components: [{ id: 'k', type: 'card', props: { title: s('Card') }, box: { x: 0, y: 0, w: 600, h: 400 } }] }
	});
	await showLayout(page, 'Holder');
	const card = page.locator('[data-wc="k"]');

	// Selected, Add puts it inside the card.
	await card.click({ position: { x: 20, y: 20 } });
	await addBadge(page);
	await expect(inCard(page)).toHaveCount(1);

	// A click around the page, which the card fills, selects nothing: Add adds on the page itself.
	const scroller = (await page.locator('.pc').boundingBox())!;
	await page.mouse.click(scroller.x + 8, scroller.y + 8);
	await expect(page.locator('.wn.is-selected')).toHaveCount(0);
	await addBadge(page);
	await expect(onPage(page)).toHaveCount(1);

	// Esc, over the canvas, does too, as does Alt+A.
	for (const key of ['Escape', 'Alt+a']) {
		await card.click({ position: { x: 20, y: 20 } });
		await expect(card).toHaveClass(/is-selected/);
		await page.mouse.move(scroller.x + 8, scroller.y + 8);
		await page.keyboard.press(key);
		await expect(page.locator('.wn.is-selected')).toHaveCount(0);
	}
	await addBadge(page);
	await expect(onPage(page)).toHaveCount(2);
	await expect(inCard(page)).toHaveCount(1);
});

test('a page that flows grows with what is on it, a Height of Fill too (E89a)', async ({ page }) => {
	const lines = Array.from({ length: 40 }, (_, i) => ({ id: `t${i}`, type: 'text', parent: 'col', props: { text: s(`Line ${i}`) } }));
	await page.request.post('/api/layouts', {
		data: { type: 'page', name: 'Long', components: [{ id: 'col', type: 'column', props: { height: s('fill') } }, ...lines] }
	});
	await showLayout(page, 'Long');
	const last = page.locator('[data-wc="t39"]');
	await expect(last).toBeAttached();
	await last.scrollIntoViewIfNeeded();
	await expect(last).toBeInViewport();
	// The sheet and the column hold all of it.
	const sheet = (await page.locator('.fs-look').boundingBox())!;
	const column = (await page.locator('[data-wc="col"]').boundingBox())!;
	const end = (await last.boundingBox())!;
	expect(column.y + column.height).toBeGreaterThanOrEqual(end.y + end.height - 1);
	expect(sheet.y + sheet.height).toBeGreaterThanOrEqual(column.y + column.height - 1);
});

test('any component on a fixed-size page is placed or flows, either way as one step (E89a)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Mixed', page: { w: 600, h: 400 },
			components: [
				{ id: 'a', type: 'badge', props: { text: s('First') }, box: { x: 20, y: 20, w: 100, h: 40 } },
				{ id: 'b', type: 'badge', props: { text: s('Second') }, box: { x: 20, y: 200, w: 100, h: 40 } }
			]
		}
	});
	await showLayout(page, 'Mixed');
	const flowsB = page.locator('.pc-item[data-root="b"]');
	const placedB = page.locator('.pc-box[data-root="b"]');

	// The second, placed, is made to flow; one undo places it again.
	await page.locator('[data-wc="b"]').click();
	await page.getByRole('button', { name: 'Flow in the Column' }).click();
	await expect(flowsB).toHaveCount(1);
	const edit = page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true });
	await expect(async () => {
		await edit.click();
		await page.getByRole('menuitem', { name: /^Undo Flow 1 Component\b/ }).click({ timeout: 250 });
	}).toPass();
	await expect(placedB).toHaveCount(1);

	// Both flow, then the second is placed again.
	for (const id of ['a', 'b']) {
		await page.locator(`[data-wc="${id}"]`).click();
		await page.getByRole('button', { name: 'Flow in the Column' }).click();
		await expect(page.locator(`.pc-item[data-root="${id}"]`)).toHaveCount(1);
	}
	await page.locator('[data-wc="b"]').click();
	await page.getByRole('button', { name: 'Place on the Page' }).click();
	await expect(placedB).toHaveCount(1);

	// One added after one that flows flows under it.
	await page.locator('[data-wc="a"]').click();
	await addBadge(page);
	await expect(page.locator('.pc-flow > .pc-item')).toHaveCount(2);
	await expect(page.locator('.pc-box')).toHaveCount(1);
});

// A column of Height Fill with more in it than fits a dashboard's three rows or a short sheet.
const tall = [
	{ id: 'col', type: 'column', props: { height: s('fill') } },
	...Array.from({ length: 12 }, (_, i) => ({ id: `t${i}`, type: 'text', parent: 'col', props: { text: s(`Line ${i}`), size: s('2xl') } }))
];

/** Whether the column holds its last line. */
const holds = (page: Page) => page.evaluate(() => {
	const col = document.querySelector('[data-wc="col"]')!.getBoundingClientRect();
	const last = document.querySelector('[data-wc="t11"]')!.getBoundingClientRect();
	return col.bottom >= last.bottom - 1;
});

test('a Height of Fill is no shorter than what is in it, published and on a dashboard (E89a)', async ({ page }) => {
	// Published, the column fills the window and grows with its lines.
	const made = await page.request.post('/api/layouts', { data: { type: 'page', name: 'Tall Page', components: tall } });
	const layout = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Blog' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address: '/tall/' } });
	expect(done.ok(), await done.text()).toBe(true);
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto('http://site.test/tall/');
	await expect(page.getByText('Line 11')).toBeAttached();
	expect(await holds(page)).toBe(true);

	// On a dashboard, the widget is fitted to all of it.
	await page.request.post('/api/layouts', { data: { name: 'Tall', asset: true, components: tall } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: /^New/ }).first().click();
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Tall' }).click();
	const body = page.getByRole('group', { name: 'Tall' }).locator('.dg-body');
	await expect.poll(() => body.evaluate((el) => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1);
	expect(await holds(page)).toBe(true);
});

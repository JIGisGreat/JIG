/* A site's Pages opened from the Sites editor in the Layout Editor: Back leads to the Sites editor
   each time, never to a page shown before (docs/editors/window/editor-types.md#opening-editors);
   and a Page with no theme of its own is drawn in its site's, as it's published
   (docs/editors/layout-editor/pages.md#its-theme). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; key: string };

async function sitesArea(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

const newPage = async (page: Page, site: Site, name: string) => {
	const made = await page.request.post(`/api/sites/${site.id}/pages/new`, { data: { name } });
	expect(made.ok(), await made.text()).toBe(true);
	return ((await made.json()) as { layout: string }).layout;
};

test('Back from a Page opened over the Sites editor returns to it, page after page', async ({ page }) => {
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as Site;
	const a = await newPage(page, site, 'About');
	const b = await newPage(page, site, 'Beans');
	const area = await sitesArea(page);
	const layoutHeader = page.getByRole('toolbar', { name: 'Layout Editor header' });
	const sitesHeader = page.getByRole('toolbar', { name: 'Sites header' });

	for (const key of [a, b]) {
		await area.locator(`[data-key="${key}"]`).dblclick();
		await expect(layoutHeader).toBeVisible();
		await layoutHeader.getByRole('button', { name: 'Back', exact: true }).click();
		await expect(area).toBeVisible();
		// Nothing more to go back to: the Sites editor was all the area showed.
		await expect(sitesHeader.getByRole('button', { name: 'Back', exact: true })).toHaveCount(0);
	}
});

test('a Page with no theme of its own is drawn in its site’s theme and side', async ({ page }) => {
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment', side: 'dark' } })).json()) as Site;
	const key = await newPage(page, site, 'About');
	const area = await sitesArea(page);
	await area.locator(`[data-key="${key}"]`).dblclick();
	const sheet = page.locator('.fs-look');
	await expect(sheet).toBeVisible();
	const dark = async () => {
		const [r, g, b] = ((await sheet.evaluate((el) => getComputedStyle(el).backgroundColor)).match(/\d+/g) ?? []).map(Number);
		return r + g + b < 150;
	};
	await expect.poll(dark).toBe(true);
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	await expect(page.getByRole('combobox', { name: 'Theme: The Site’s' })).toBeVisible();
	// Its own theme, on its own side, wins.
	await page.getByRole('combobox', { name: 'Theme: The Site’s' }).click();
	await page.getByRole('option', { name: 'JIG Default' }).click();
	await expect.poll(dark).toBe(false);
});

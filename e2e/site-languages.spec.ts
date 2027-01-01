/* A site in more than one language (docs/library/sites/languages.md): Other Languages set in the
   Settings view, then a Page's translation made from its row's right-click, a draft under the
   language's prefix, and undone. What the engine does with them is its tests'
   (engine/tests/test_site_language.py). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; languages: string[]; drafts: { layout: string; address: string; title: string }[] };

async function openSites(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

test('Other Languages in Settings, and a Page’s translation made from its right-click (E158)', async ({ page }) => {
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Bilingual', language: 'en-CA' } })).json()) as Site;
	const made = await page.request.post(`/api/sites/${site.id}/pages/new`, { data: { name: 'About', address: '/about/' } });
	expect(made.ok(), await made.text()).toBe(true);
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;
	const area = await openSites(page);

	// Other Languages, typed as tags separated by commas.
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Settings/ }).click();
	const other = area.getByRole('textbox', { name: 'Other Languages' });
	await other.fill('FR');
	await other.press('Tab');
	await expect.poll(async () => (await got()).languages).toEqual(['fr']);
	await expect(other).toHaveValue('fr');

	// New Translation from About's right-click: About (fr), a draft at /fr/about/.
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Pages/ }).click();
	const row = (title: string) => area.getByRole('option').filter({ has: page.locator('.sr-title').getByText(title, { exact: true }) });
	await row('About').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'New Translation' }).hover();
	await page.getByRole('menuitem', { name: /^Français/ }).click();
	await expect(row('About (fr)')).toContainText('/fr/about/');
	expect((await got()).drafts.map((d) => d.address).sort()).toEqual(['/about/', '/fr/about/']);

	// Undone, the copy is gone.
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect(row('About (fr)')).toHaveCount(0);
	expect((await got()).drafts.map((d) => d.title)).toEqual(['About']);
});

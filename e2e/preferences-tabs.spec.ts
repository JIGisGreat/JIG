/* Preferences' inner tabs (docs/editors/preferences/layout.md#layout) and links to a page or a tab
   (docs/editors/preferences/layout.md#links): each page's tab kept with the area, a search over
   every tab, a search across every page going to what it found (E82b), Connections' line to AI's
   Model Providers, and the pages the menus open on (E82a). */

import type { Page } from '@playwright/test';
import { expect, menu, openLayout, test } from './fixtures.ts';

async function preferences(page: Page, category: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: category, exact: true }).click();
}

test('a page is split into tabs, kept with the area; a search shows every tab; a link goes to a tab elsewhere (E82a)', async ({ page, request }) => {
	await preferences(page, 'Interface');
	const tabs = page.getByRole('tablist', { name: 'Interface tabs' });
	await expect(tabs.getByRole('tab', { name: 'Display', exact: true })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByText('Open Editors', { exact: true })).toHaveCount(0);
	await tabs.getByRole('tab', { name: 'Editors', exact: true }).click();
	await expect(page.getByText('Open Editors', { exact: true })).toBeVisible();
	await expect.poll(async () => JSON.stringify(await (await request.get('/api/layout')).json())).toContain('"tabs":{"interface":"editors"}');
	await page.reload();
	await expect(tabs.getByRole('tab', { name: 'Editors', exact: true })).toHaveAttribute('aria-selected', 'true');

	// Searching shows what matches on every tab, without the tabs.
	const search = page.getByRole('searchbox', { name: 'Search Preferences' });
	await search.fill('Resolution Scale');
	await expect(page.getByText('Display', { exact: true })).toBeVisible();
	await expect(tabs).toHaveCount(0);
	await search.fill('');

	// Connections' line goes to AI's Model Providers.
	await page.getByRole('tab', { name: 'Connections', exact: true }).click();
	await page.getByRole('button', { name: 'AI › Model Providers' }).click();
	await expect(page.getByRole('tab', { name: 'AI', exact: true })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('tablist', { name: 'AI tabs' }).getByRole('tab', { name: 'Model Providers' })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('group', { name: 'JIG', exact: true })).toBeVisible();
});

test('a found panel goes to its page and tab, highlighted; clearing the search comes back to where it was (E82b)', async ({ page }) => {
	await preferences(page, 'Interface');
	const body = page.locator('.pe-body');
	await page.setViewportSize({ width: 1280, height: 500 });
	const was = await body.evaluate((el) => (el.scrollTop = 60));
	const search = page.getByRole('searchbox', { name: 'Search Preferences' });
	await search.fill('runtime');
	await expect(page.getByRole('button', { name: 'System', exact: true })).toBeVisible();
	await expect(page.getByRole('tab', { name: 'Interface', exact: true })).toHaveAttribute('aria-selected', 'true');
	// Cleared, it's the page, tab and scroll it was.
	await search.fill('');
	await expect(page.getByRole('tablist', { name: 'Interface tabs' }).getByRole('tab', { name: 'Display' })).toHaveAttribute('aria-selected', 'true');
	await expect.poll(() => body.evaluate((el) => el.scrollTop)).toBe(was);

	// A category with matches scrolls to its heading; the place over a card goes there.
	await search.fill('runtime');
	await page.getByRole('tab', { name: 'System', exact: true }).click();
	await expect(page.getByRole('button', { name: 'System', exact: true })).toBeInViewport();
	await page.getByRole('button', { name: 'System › Runtimes' }).first().click();
	await expect(search).toHaveValue('');
	await expect(page.getByRole('tab', { name: 'System', exact: true })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('tablist', { name: 'System tabs' }).getByRole('tab', { name: 'Runtimes' })).toHaveAttribute('aria-selected', 'true');
	const card = page.locator('[data-pref="system/runtimes"]');
	await expect(card).toHaveClass(/is-flash/);
	await expect(card).toBeInViewport();
	await expect(card).not.toHaveClass(/is-flash/);

	// A page's heading goes to its first match; a faded category opens its page, leaving the search.
	await search.fill('maximized');
	await page.getByRole('button', { name: 'Themes', exact: true }).click();
	await expect(page.getByRole('tablist', { name: 'Themes tabs' }).getByRole('tab', { name: 'Theme', exact: true })).toHaveAttribute('aria-selected', 'true');
	await search.fill('maximized');
	const faded = page.getByRole('tab', { name: 'Imports', exact: true });
	await expect(faded).toHaveClass(/is-dim/);
	await faded.click();
	await expect(search).toHaveValue('');
	await expect(faded).toHaveAttribute('aria-selected', 'true');
});

test('searching Preferences opened on its own shows every page\'s matches, and a place goes there (E82b)', async ({ page }) => {
	await openLayout(page);
	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('searchbox', { name: 'Search Preferences' }).fill('token');
	await expect(prefs.getByRole('button', { name: 'Account', exact: true })).toBeVisible();
	await prefs.getByRole('button', { name: 'Account › API Tokens' }).first().click();
	await expect(prefs.getByRole('tablist', { name: 'Account tabs' }).getByRole('tab', { name: 'API Tokens' })).toHaveAttribute('aria-selected', 'true');
});

test('opened from the Edit menu, Preferences starts on Interface, and File › Restore Defaults… on Defaults (E82a)', async ({ page }) => {
	await openLayout(page);
	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await expect(prefs.getByRole('tab', { name: 'Interface', exact: true })).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('Escape');
	await menu(page, 'File', 'Restore Defaults…');
	await expect(prefs.getByRole('tab', { name: 'Defaults', exact: true })).toHaveAttribute('aria-selected', 'true');
	await expect(prefs.getByRole('tablist', { name: 'Defaults tabs' }).getByRole('tab', { name: 'Shipped' })).toHaveAttribute('aria-selected', 'true');
});

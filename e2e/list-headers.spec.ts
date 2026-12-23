/* Search and filter in the editors that show many things
 * (docs/editors/window/area-header.md#search-and-filter). */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

test.use({ viewport: { width: 1400, height: 800 } });

async function show(page: Page, type: string) {
	await page.getByRole('toolbar', { name: /header$/ }).first().getByRole('button', { name: /^Editor type:/ }).click();
	await page.getByRole('menuitem', { name: type, exact: true }).click();
	return page.getByRole('toolbar', { name: `${type} header` }).first();
}

test('every editor that shows many things has the search and the filter in its header’s middle (S15)', async ({ page }) => {
	await openLayout(page);
	for (const type of ['Tasks', 'Automations', 'Info', 'Database', 'File Browser', 'Resource Manager']) {
		const middle = (await show(page, type)).locator('.ah-centre');
		await expect(middle.getByRole('searchbox'), type).toBeVisible();
		// Info's levels are a bar, with their counts, until put in the funnel.
		const filter = type === 'Info' ? middle.getByRole('radio', { name: /^Errors/ }).locator('..') : middle.getByRole('button', { name: /^(Filter|Conditions)/ });
		await expect(filter, type).toBeVisible();
	}
});

test('an editor’s filters can go in its header instead of the funnel, and Info’s are there by default (S15)', async ({ page }) => {
	await openLayout(page);
	const header = await show(page, 'Info');
	await expect(header.getByRole('radio', { name: /^Errors/ })).toBeAttached();
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Filters in the Header/ }).click();
	await expect(header.getByRole('radio', { name: /^Errors/ })).toHaveCount(0);
	await header.getByRole('button', { name: 'Filter', exact: true }).click();
	await expect(page.getByRole('dialog', { name: 'Filter' }).getByRole('radio', { name: /^Errors/ })).toBeAttached();
});

test('search matches each word on its own, and × or Esc clears it (S15)', async ({ page }) => {
	await openLayout(page);
	const info = page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: 'Info header' }) }).first();
	const search = info.getByRole('searchbox', { name: 'Search the log' });
	const rows = info.getByRole('log').locator('.ie-row');
	// The log's oldest entry, drawn once scrolled to: only the rows in view are (H45). Not JIG's
	// start, which a long run's later entries push out of the log (it keeps 2,000).
	const { entries } = (await (await page.request.get('/api/log')).json()) as { entries: { message: string }[] };
	const oldest = info.locator('.ie-message').filter({ hasText: entries[0].message });
	const first = () =>
		expect(async () => {
			await info.getByRole('log').hover();
			await page.mouse.wheel(0, -1e6);
			await expect(oldest.first()).toBeVisible({ timeout: 500 });
		}).toPass();
	await first();

	// Words in another order, each found on its own.
	await search.fill('chats clear');
	await expect(rows.filter({ hasText: 'Clear Temporary Chats' }).first()).toBeVisible();
	await expect(rows.filter({ hasNotText: /chats/i })).toHaveCount(0);

	await info.getByRole('button', { name: 'Clear search' }).click();
	await expect(search).toHaveValue('');
	await expect(search).toBeFocused();
	await first();

	await search.fill('nothing like this');
	await expect(rows).toHaveCount(0);
	await search.press('Escape');
	await expect(search).toHaveValue('');
	await first();
});

test('the funnel opens the editor’s filters, which stay open while a dropdown in them is used (S15)', async ({ page }) => {
	await openLayout(page);
	const header = await show(page, 'Tasks');
	await header.getByRole('button', { name: 'Filter' }).click();
	const panel = page.getByRole('dialog', { name: 'Filter' });
	await panel.getByRole('combobox', { name: /^Assignee/ }).click();
	await page.getByRole('option', { name: 'Agents', exact: true }).click();
	await expect(panel).toBeVisible();

	// The funnel says how the list is narrowed.
	await expect(header.getByRole('button', { name: 'Filter: Agents' })).toBeVisible();
	await panel.getByRole('button', { name: 'Reset' }).click();
	await expect(header.getByRole('button', { name: 'Filter', exact: true })).toBeVisible();

	// Esc closes it.
	await page.keyboard.press('Escape');
	await expect(panel).toHaveCount(0);
});

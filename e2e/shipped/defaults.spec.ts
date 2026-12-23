/* Preferences › Defaults on the defaults JIG ships (playwright.shipped.config.ts): the shipped
   workspaces are listed with the rest, and a deleted one is brought back from there. */

import { expect, test } from '../fixtures.ts';

test('a deleted shipped workspace is listed under Workspaces in Defaults, and restored from there', async ({ page, request }) => {
	await page.goto('/');
	await expect(page.locator('.tb-tab').first()).toHaveText('Home', { timeout: 60_000 });
	expect((await request.delete('/api/workspaces/ws-calendar')).ok()).toBe(true);
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'File', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Restore Defaults…', exact: true }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	const table = prefs.locator('table', { has: page.getByRole('columnheader', { name: 'Workspaces', exact: true }) });
	const row = table.getByRole('row', { name: /Calendar/ });
	await expect(row).toContainText('Deleted');
	await row.getByRole('button', { name: 'Restore', exact: true }).click();
	await expect(row).toContainText('Unchanged');
	expect((await request.get('/api/workspaces/ws-calendar')).ok()).toBe(true);
});

/* Share Assets on the defaults JIG ships (playwright.shipped.config.ts): JIG's own assets carry
   their author and licence, so none asks for them, and the built-in themes aren't offered, as a
   package never carries one. */

import { expect, test } from '../fixtures.ts';

test('Share Assets offers JIG’s own assets ready to share, and no built-in theme', async ({ page }) => {
	await page.goto('/');
	await expect(page.locator('.tb-tab').first()).toHaveText('Home', { timeout: 60_000 });
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'File', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Share Assets…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Share Assets' });
	await expect(dialog.getByRole('checkbox', { name: 'Summarize', exact: true })).toBeVisible();
	await expect(dialog.getByRole('checkbox', { name: 'Assistant', exact: true })).toBeVisible();
	for (const theme of ['JIG Default', 'JIG Classic', 'Warm', 'Slate', 'High Contrast'])
		await expect(dialog.getByRole('checkbox', { name: theme, exact: true })).toHaveCount(0);
	await expect(dialog.getByText(/needs (description|author|licence)/)).toHaveCount(0);
});

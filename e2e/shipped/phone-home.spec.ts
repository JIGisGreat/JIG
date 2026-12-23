/* Home as JIG ships it, on a phone (playwright.shipped.config.ts): Welcome reads whole and says
   what a phone does, with no keys to press there. */

import { expect, test } from '../fixtures.ts';

test('Home’s Welcome reads on a phone', async ({ page }) => {
	await page.goto('/');
	await expect(page.getByText('Welcome to JIG', { exact: true })).toBeVisible();
	const phone = page.getByText(/On a phone, Home is view-only/);
	await phone.scrollIntoViewIfNeeded();
	await expect(phone).toBeVisible();
	await page.screenshot({ path: test.info().outputPath('phone-home.png'), fullPage: true });
});

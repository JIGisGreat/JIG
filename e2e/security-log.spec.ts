/* Info's Security source (docs/editors/info.md#sources, docs/architecture/safeguards/automated-attacks.md#the-security-log):
   the engine's security log shown in its own source, without Clear Log. The suite's sign-ins are
   setup's and the other tests', so the log's entries here are stood in for; the engine's own
   endpoint is asked too, which answers only a session. */

import { expect, openLayout, test } from './fixtures.ts';

test('shows the security log as Info’s Security source, with no Clear Log', async ({ page, request }) => {
	const real = await request.get('/api/account/security-log');
	expect(real.ok()).toBe(true);
	expect(Array.isArray(((await real.json()) as { entries: unknown }).entries)).toBe(true);

	await page.route('**/api/account/security-log', (route) => route.fulfill({
		json: { entries: [
			{ time: 1797152400, level: 'warning', source: 'jig', security: 'new_browser', message: 'Signed in from a new browser: Firefox on Linux, from 192.0.2.7' },
			{ time: 1797152700, level: 'info', source: 'jig', security: 'token_made', message: 'Made the API token “Backups”' }
		] }
	}));
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Info header' });
	await header.getByRole('button', { name: 'Source: JIG' }).click();
	await page.getByRole('menuitem', { name: 'Security' }).click();

	await expect(header.getByRole('button', { name: 'Source: Security' })).toBeVisible();
	const log = page.getByRole('log');
	await expect(log.getByText('Signed in from a new browser: Firefox on Linux, from 192.0.2.7')).toBeVisible();
	await expect(log.getByText('Made the API token “Backups”')).toBeVisible();
	// Only the engine writes it, and nothing here clears it.
	await expect(header.getByRole('button', { name: 'Clear the log' })).toHaveCount(0);
});

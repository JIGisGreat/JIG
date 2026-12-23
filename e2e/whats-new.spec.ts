/* What's New (docs/editors/window/commands.md#whats-new): shown by itself after an update, not on a
   new install, and from the JIG menu any time. */

import { expect, menu, test, putLayout } from './fixtures.ts';
import type { APIRequestContext, Locator } from '@playwright/test';

const marked = (group: Locator) => group.getByText('New', { exact: true });

/** A build's accordion, opened or closed by its header. */
const header = (dialog: Locator, build: string) => dialog.getByRole('group', { name: build }).getByRole('button').first();

const savedLayout = async (request: APIRequestContext) => await (await request.get('/api/layout')).json();

test("an install updated from v0.1 is shown what's new once, and a new one isn't (128f)", async ({ page, request }) => {
	await page.goto('/');
	await expect(page.getByRole('tab', { name: 'Home' })).toBeVisible();
	await expect.poll(async () => (await savedLayout(request)).whats_new ?? null).not.toBeNull();
	const dialog = page.getByRole('dialog', { name: 'What’s New' });
	await expect(dialog).toHaveCount(0);

	// A layout saved by v0.1, before What's New.
	const layout = await savedLayout(request);
	const newest = layout.whats_new;
	delete layout.whats_new;
	await putLayout(page, request, layout);
	await page.reload();
	await expect(dialog).toBeVisible();
	// Releases with builds not seen open by themselves, their builds' items together by domain;
	// older ones are closed until opened.
	await expect(marked(dialog.getByRole('group', { name: 'JIG 0.2.0' }))).toBeVisible();
	await expect(dialog.getByRole('group', { name: 'JIG 0.2.0' }).getByRole('group', { name: 'Tasks, calendar & mail' })).toContainText('Calendar');
	await expect(header(dialog, 'JIG 0.1.0')).toHaveAttribute('aria-expanded', 'false');
	await header(dialog, 'JIG 0.1.0').click();
	await expect(dialog.getByRole('group', { name: 'JIG 0.1.0' })).toContainText('Workflows from nodes');
	await expect(marked(dialog.getByRole('group', { name: 'JIG 0.1.0' }))).toHaveCount(0);

	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect(dialog).toHaveCount(0);
	await expect.poll(async () => (await savedLayout(request)).whats_new).toBe(newest);
	await page.reload();
	await expect(page.getByRole('tab', { name: 'Home' })).toBeVisible();
	await expect(dialog).toHaveCount(0);

	// The JIG menu opens it, nothing marked, and an item opens its editor.
	await menu(page, 'Help', 'What’s New');
	await expect(dialog).toBeVisible();
	await expect(marked(dialog.getByRole('group', { name: 'JIG 0.2.0' }))).toHaveCount(0);
	await expect(header(dialog, 'JIG 0.2.0')).toHaveAttribute('aria-expanded', 'false');
	await header(dialog, 'JIG 0.2.0').click();
	await dialog.getByRole('group', { name: 'JIG 0.2.0' }).getByRole('button', { name: 'Open the Calendar' }).click();
	await expect(dialog).toHaveCount(0);
	await expect(page.getByRole('dialog', { name: 'Calendar' })).toBeVisible();
});

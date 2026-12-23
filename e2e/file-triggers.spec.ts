/* The File changed trigger (docs/architecture/file-watching.md#the-trigger): set in the Automations
   editor's sidebar, and run by a file another program writes into its folder. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';

test('a File Changed trigger is set in the sidebar and runs for a file written into its folder (Q29 36ca)', async ({ page, request }) => {
	const made = await (await request.post('/api/automations', { data: { name: 'Watch Inbox', enabled: true, triggers: [] } })).json();
	const { paths } = await (await request.get('/api/health')).json();
	const inbox = join(paths.files, 'inbox');
	mkdirSync(inbox, { recursive: true });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Automations', exact: true }).click();
	await page.locator('tbody tr').filter({ hasText: 'Watch Inbox' }).click();

	await page.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'File Changed' }).click();
	await expect(page.locator('.tf-text', { hasText: 'when a file changes in a folder not chosen yet' })).toBeVisible();
	// The Folder's change is held until Names is typed too, so Names is changed before it has
	// landed and must keep it (H78).
	let release = () => {};
	const held = new Promise<void>((r) => (release = r));
	await page.route(`**/api/automations/${made.id}`, async (route) => {
		if (route.request().method() === 'PATCH' && route.request().postDataJSON().triggers?.[0]?.folder === 'inbox') await held;
		await route.continue();
	}, { times: 1 });
	const folder = page.getByRole('textbox', { name: 'Folder' });
	await folder.fill('inbox');
	await folder.press('Enter');
	const names = page.getByRole('textbox', { name: 'Names' });
	await names.fill('*.txt');
	await names.press('Enter');
	release();
	await expect(page.locator('.tf-text', { hasText: 'when a file is created in “inbox”, named *.txt' })).toBeVisible();
	const trigger = async () => (await (await request.get(`/api/automations/${made.id}`)).json()).triggers[0];
	await expect.poll(async () => (await trigger()).pattern).toBe('*.txt');
	expect(await trigger()).toMatchObject({ kind: 'file_changed', folder: 'inbox', depth: 0, changes: ['created'] });

	// It runs nothing, so its run fails, which its runs show: what matters is that it fired.
	writeFileSync(join(inbox, 'from-elsewhere.txt'), 'written by another program');
	await expect.poll(async () => (await (await request.get(`/api/automations/${made.id}`)).json()).history[0]?.trigger, { timeout: 15000 }).toBe('file_changed');
});

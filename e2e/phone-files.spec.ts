/* The file dialog on a phone (docs/editors/file-browser/file-dialog.md#on-a-phone): it opens with
   Places and the sidebar closed, the list given the screen; Places slides over it with Close and
   closes as a place is picked, so a file and a folder can both be chosen. They run in the browser
   suite's phone project (playwright.config.ts). */

import { expect, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const tab = (page: Page, name: string) => page.getByRole('tablist', { name: 'Places' }).getByRole('tab', { name, exact: true });

const put = (page: Page, path: string) => page.request.put('/api/files/text', { data: { path, text: 'High tide at six.\n', overwrite: true } });

test('Attach in a chat: Places opened and a place picked, then a file attached', async ({ page }) => {
	await put(page, 'Harbour/tides.txt');
	await page.goto('/');
	await tab(page, 'Chat').click();
	await page.getByRole('button', { name: 'Temporary Chat' }).click();
	const composer = page.getByRole('group', { name: 'Message composer' });
	await composer.getByRole('button', { name: 'Attach', exact: true }).click();

	const dialog = page.getByRole('dialog', { name: 'Attach' });
	const places = dialog.getByRole('complementary', { name: 'Places' });
	const list = dialog.locator('.fb-main');
	// Closed at first, the list given the dialog's width.
	await expect(places).toHaveCount(0);
	expect((await list.boundingBox())!.width).toBeGreaterThan(300);

	// Opened, it can be closed, and closes itself once a place is picked.
	await dialog.getByRole('button', { name: 'Places', exact: true }).click();
	await places.getByRole('button', { name: 'Close' }).click();
	await expect(places).toHaveCount(0);
	await dialog.getByRole('button', { name: 'Places', exact: true }).click();
	await places.getByRole('button', { name: 'Home', exact: true }).click();
	await expect(places).toHaveCount(0);

	await dialog.getByRole('option', { name: /Harbour/ }).dblclick();
	await dialog.getByRole('option', { name: /tides\.txt/ }).click();
	await dialog.getByRole('button', { name: 'Attach', exact: true }).click();
	await expect(dialog).toHaveCount(0);
	await expect(composer.getByText('tides.txt')).toBeVisible();
});

test('File Changed’s folder chosen in New Automation', async ({ page }) => {
	await put(page, 'Harbour/tides.txt');
	await page.goto('/');
	await tab(page, 'Automations').click();
	await page.getByRole('toolbar', { name: 'Automations header' }).getByRole('button', { name: 'New' }).click();
	const form = page.getByRole('form', { name: 'New Automation' });
	await form.getByRole('combobox', { name: 'Trigger' }).click();
	await page.getByRole('option', { name: 'File Changed' }).click();
	await form.getByRole('button', { name: 'Choose Folder' }).click();

	const dialog = page.getByRole('dialog', { name: 'Choose the Folder to Watch' });
	await dialog.getByRole('button', { name: 'Places', exact: true }).click();
	await dialog.getByRole('complementary', { name: 'Places' }).getByRole('button', { name: 'Home', exact: true }).click();
	await dialog.getByRole('option', { name: /Harbour/ }).click();
	await dialog.getByRole('button', { name: 'Accept' }).click();
	await expect(dialog).toHaveCount(0);
	await expect(form.getByRole('textbox', { name: 'Folder' })).toHaveValue('Harbour');
});

/* Path inputs pick in the file dialog (docs/graph/nodes/input-widgets.md#paths). */

import { addNode, expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const put = (page: Page, path: string) => page.request.put('/api/files/text', { data: { path, text: 'Hi\n', overwrite: true } });

const node = (page: Page, name: string) => page.locator('.svelte-flow__node').filter({ hasText: name }).last();

test('a file picked for Load File fills Folder and File (adb0)', async ({ page }) => {
	await put(page, 'docs/plan.md');
	await openLayout(page);
	await addNode(page, 'Load File');
	const load = node(page, 'Load File');
	await load.getByRole('button', { name: 'Choose File' }).click();

	const dialog = page.getByRole('dialog', { name: 'Choose File' });
	await dialog.getByRole('option', { name: /docs/ }).dblclick();
	await dialog.getByRole('option', { name: /plan\.md/ }).click();
	await dialog.getByRole('button', { name: 'Accept' }).click();

	// Inside the files folder, so kept relative to it.
	await expect(load.getByRole('textbox', { name: 'Folder' })).toHaveValue('docs');
	await expect(load.getByRole('textbox', { name: 'File' })).toHaveValue('plan.md');
});

test('a folder picked for Load Folder, from folders only (9c2b)', async ({ page }) => {
	await put(page, 'docs/plan.md');
	await put(page, 'readme.txt');
	await openLayout(page);
	await addNode(page, 'Load Folder');
	const load = node(page, 'Load Folder');
	await load.getByRole('button', { name: 'Choose Folder' }).click();

	const dialog = page.getByRole('dialog', { name: 'Choose Folder' });
	await expect(dialog.getByRole('option', { name: /docs/ })).toBeVisible();
	await expect(dialog.getByRole('option', { name: /readme\.txt/ })).toHaveCount(0);
	await dialog.getByRole('option', { name: /docs/ }).click();
	await dialog.getByRole('button', { name: 'Accept' }).click();
	await expect(load.getByRole('textbox', { name: 'Folder' })).toHaveValue('docs');

	// Opened again, it starts in the folder the input names.
	await load.getByRole('button', { name: 'Choose Folder' }).click();
	await expect(page.getByRole('dialog', { name: 'Choose Folder' }).getByRole('textbox', { name: 'File name' })).toBeVisible();
	await expect(page.getByRole('dialog', { name: 'Choose Folder' }).getByRole('option', { name: /docs/ })).toHaveCount(0);
});

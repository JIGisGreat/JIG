/* JIG's trash in the File Browser (docs/editors/file-browser/trash.md). */

import { expect, openLayout, test } from './fixtures.ts';

test('Delete moves a file into the trash, shown under Places, and Restore puts it back', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: 'notes/draft.txt', text: 'draft', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'notes' }).dblclick();
	await page.getByRole('option', { name: /draft\.txt/ }).click();
	await page.keyboard.press('Delete');
	await page.getByRole('dialog').getByRole('button', { name: 'Move to Trash' }).click();
	await expect(page.getByRole('option', { name: /draft\.txt/ })).toHaveCount(0);

	await page.getByRole('button', { name: 'Trash', exact: true }).click();
	const row = page.getByRole('option', { name: /draft\.txt/ });
	await expect(row).toContainText('notes');
	await row.click();
	await page.getByRole('button', { name: 'Restore' }).click();
	await expect(page.getByRole('option', { name: /draft\.txt/ })).toBeVisible();
	const text = await (await page.request.get('/api/files/text?path=notes/draft.txt')).json();
	expect(text.text).toBe('draft');
	const trash = await (await page.request.get('/api/files/trash')).json();
	expect(trash.items).toHaveLength(0);
});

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
	await expect(row).toContainText('Home › notes');
	await row.click();
	await page.getByRole('button', { name: 'Restore' }).click();
	// It stays in the trash, and the toast shows where it went.
	await expect(page.getByText('The trash is empty.')).toBeVisible();
	await expect(page.getByText('Restored “draft.txt” to Home › notes.')).toBeVisible();
	await page.getByRole('button', { name: 'Show', exact: true }).click();
	await expect(page.getByRole('option', { name: /draft\.txt/ })).toHaveAttribute('aria-selected', 'true');
	const text = await (await page.request.get('/api/files/text?path=notes/draft.txt')).json();
	expect(text.text).toBe('draft');
	const trash = await (await page.request.get('/api/files/trash')).json();
	expect(trash.items).toHaveLength(0);
});

test('several go into the trash in one request, and its list works from the keyboard', async ({ page }) => {
	for (const n of ['a', 'b', 'c']) await page.request.put('/api/files/text', { data: { path: `pile/${n}.txt`, text: n, overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'pile' }).dblclick();
	await page.getByRole('option', { name: /a\.txt/ }).click();
	await page.keyboard.press('a');
	await page.keyboard.press('Delete');
	const requests: string[] = [];
	page.on('request', (r) => { if (r.url().includes('/api/files') && ['POST', 'DELETE'].includes(r.method())) requests.push(r.method()); });
	await page.getByRole('dialog').getByRole('button', { name: 'Move to Trash' }).click();
	await expect(page.getByText('Moved 3 items to the trash.').first()).toBeVisible();
	expect(requests).toEqual(['POST']);

	await page.getByRole('button', { name: 'Trash', exact: true }).click();
	const rows = page.getByRole('listbox', { name: 'Trash' }).getByRole('option');
	await expect(rows).toHaveCount(3);
	const selected = page.getByRole('listbox', { name: 'Trash' }).getByRole('option', { selected: true });
	// The keys act on a row with focus, wherever the pointer is.
	await page.mouse.move(0, 0);
	await rows.first().focus();
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('End');
	await expect(selected).toHaveCount(1);
	await expect(rows.nth(2)).toHaveAttribute('aria-selected', 'true');
	await expect(rows.nth(2)).toBeFocused();
	await page.keyboard.press('Shift+ArrowUp');
	await expect(selected).toHaveCount(2);
	await page.keyboard.press('Home');
	await expect(selected).toHaveCount(1);
	await page.keyboard.press('Enter');
	await expect(rows).toHaveCount(2);
	await expect(selected).toHaveCount(1);
	await expect(rows.first()).toBeFocused();
	await page.keyboard.press('Delete');
	await expect(page.getByRole('dialog', { name: /permanently/ })).toBeVisible();
});

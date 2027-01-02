/* Where focus goes as a menu closes (docs/editors/window/commands.md#context-menus). */

import { expect, openLayout, test } from './fixtures.ts';

test('a menu of its own editor’s gives focus back to its row as Esc closes it, and a right-click elsewhere than focus doesn’t', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const tree = page.getByRole('tree', { name: 'Catalogues' });
	const row = tree.getByRole('treeitem').filter({ hasText: 'Workflows' }).first();
	const menu = page.getByRole('menu', { name: 'Catalogue', exact: true });
	await row.focus();
	await page.keyboard.press('Shift+F10');
	await expect(menu).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(menu).toBeHidden();
	await expect(row).toBeFocused();
	// The event alone, as a canvas that keeps a press from moving focus has it.
	const search = page.getByRole('searchbox').first();
	await search.focus();
	await row.dispatchEvent('contextmenu', { clientX: 100, clientY: 200 });
	await expect(menu).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(menu).toBeHidden();
	await expect(search).not.toBeFocused();
});

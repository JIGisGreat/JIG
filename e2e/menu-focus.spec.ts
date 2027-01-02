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

test('the top bar’s menus open by Down and are gone between by Left and Right', async ({ page }) => {
	await openLayout(page);
	const top = page.getByRole('toolbar', { name: 'Top bar' });
	const jig = top.getByRole('button', { name: 'JIG', exact: true });
	await jig.focus();
	// Down opens only a button reached by keyboard.
	await page.keyboard.press('Tab');
	await page.keyboard.press('Shift+Tab');
	await page.keyboard.press('ArrowDown');
	await expect(jig).toHaveAttribute('aria-expanded', 'true');
	await page.keyboard.press('ArrowRight');
	const file = top.getByRole('button', { name: 'File', exact: true });
	await expect(file).toHaveAttribute('aria-expanded', 'true');
	await expect(jig).toHaveAttribute('aria-expanded', 'false');
	await page.keyboard.press('Escape');
	await expect(file).toBeFocused();
});

test('the Editor Type menu leaves focus on the button, the new editor’s after a pick', async ({ page }) => {
	await openLayout(page);
	const button = page.getByRole('button', { name: 'Editor type: Node Editor' });
	await button.focus();
	await page.keyboard.press('Enter');
	await page.keyboard.press('Escape');
	await expect(button).toBeFocused();
	await page.keyboard.press('Enter');
	await page.keyboard.type('Calendar');
	await page.keyboard.press('Enter');
	await expect(page.getByRole('button', { name: 'Editor type: Calendar' })).toBeFocused();
});

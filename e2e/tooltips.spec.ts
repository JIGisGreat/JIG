/* The theme's tooltips (docs/editors/window/forms.md#tooltips, 8aef): one bubble for the whole
   window, shown for whatever is under the pointer after half a second, put away by leaving it or a
   press, and never the browser's own. */

import { addNode, expect, openLayout, overCanvas, test } from './fixtures.ts';

test('a button shows the theme\'s tooltip, not the browser\'s, until the pointer leaves or presses (8aef)', async ({ page }) => {
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	const save = header.getByRole('button', { name: 'Save' });
	const tip = page.getByRole('tooltip');

	await expect(save).not.toHaveAttribute('title');
	await save.hover();
	await expect(tip).toHaveText('Save (Ctrl+S)');
	await expect(save).toHaveAttribute('aria-describedby', await tip.getAttribute('id') ?? '');

	await page.mouse.move(5, 300);
	await expect(tip).toHaveCount(0);

	await save.hover();
	await expect(tip).toBeVisible();
	await page.mouse.down();
	await expect(tip).toHaveCount(0);
	await page.mouse.up();
});

test('a disabled button shows its tooltip too (8aef)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	// Nowhere to go back to in a File Browser just opened.
	const back = page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Back' });
	await expect(back).toBeDisabled();
	await back.hover();
	await expect(page.getByRole('tooltip')).toHaveText('Back (Alt+Left)');
});

test('a browser title from code that isn\'t ours is taken over when hovered (8aef)', async ({ page }) => {
	await openLayout(page);
	// Svelte Flow's zoom buttons have their own titles.
	const zoom = page.locator('.svelte-flow__controls-zoomin');
	await expect(zoom).toHaveAttribute('title', 'Zoom In');
	await zoom.hover();
	await expect(page.getByRole('tooltip')).toHaveText('Zoom In');
	await expect(zoom).not.toHaveAttribute('title');
	await expect(page.getByRole('button', { name: 'Zoom In' })).toBeVisible();
});

test("a socket's description shows over its field and its name, not only the socket", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Format String');
	const fs = page.locator('.svelte-flow__node').filter({ hasText: 'Format String' });
	const tip = page.getByRole('tooltip');

	// An input's field: the row's tooltip, the field having none of its own.
	await fs.getByRole('textbox', { name: 'Format' }).hover();
	await expect(tip).toContainText('Format (String)');
	await expect(tip).toContainText('where each input goes');

	// An output's name.
	await page.mouse.move(5, 300);
	await expect(tip).toHaveCount(0);
	await fs.locator('.gn-row--out .gn-name', { hasText: 'String' }).hover();
	await expect(tip).toContainText('String (String)');
});

test("the Node tab's fields show their socket's tooltip, linked ones too", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Format String');
	const fs = page.locator('.svelte-flow__node').filter({ hasText: 'Format String' });
	const tip = page.getByRole('tooltip');
	await overCanvas(page, 600, 100);
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await sidebar.getByRole('tab', { name: 'Node' }).click();

	await sidebar.getByRole('textbox', { name: 'Format' }).hover();
	await expect(tip).toContainText('Format (String)');

	// Linked, its field is inert, which the pointer passes through: the tooltip is on its row.
	const other = page.locator('.svelte-flow__node').filter({ hasNotText: 'Format String' }).first();
	await other.locator('.svelte-flow__handle.source').first().dragTo(fs.locator('[data-handleid="in:format"]'));
	await fs.click();
	await page.mouse.move(5, 300);
	await expect(tip).toHaveCount(0);
	await sidebar.locator('.sb-row', { has: page.locator('.nv-linked') }).first().hover({ position: { x: 20, y: 8 } });
	await expect(tip).toContainText('Format (String)');
});

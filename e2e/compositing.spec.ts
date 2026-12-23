/* Sockets a menu names (docs/graph/nodes/menus-and-panels.md#names-a-menu-gives): Separate Colour's
   outputs take their Mode's names, as Blender's do, their ids kept so links stay. */

import { expect, openLayout, overCanvas, test } from './fixtures.ts';

test("Separate Colour's outputs are named by its Mode, their ids kept", async ({ page }) => {
	await openLayout(page);
	// Utilities' Separate Colour, a field's (F45f), is listed first; this is Media's.
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('Separate Colour');
	await page.getByRole('menuitem', { name: 'Separate Colour' }).filter({ hasText: 'Media › Mix' }).click();
	const sep = page.locator('.svelte-flow__node').filter({ hasText: 'Separate Colour' });
	const names = (...shown: string[]) => Promise.all(shown.map((n) => expect(sep.getByText(n, { exact: true })).toBeVisible()));
	const choose = async (value: string) => {
		await sep.getByRole('combobox', { name: /^Mode:/ }).click();
		await page.getByRole('option', { name: value, exact: true }).click();
	};

	await names('Red', 'Green', 'Blue', 'Alpha');
	await expect(sep.getByRole('combobox', { name: /^YCbCr Mode:/ })).toHaveCount(0);

	await choose('HSL');
	await names('Hue', 'Saturation', 'Lightness', 'Alpha');
	await expect(sep.getByText('Red', { exact: true })).toHaveCount(0);

	await choose('YCbCr');
	await names('Y', 'Cb', 'Cr');
	await expect(sep.getByRole('combobox', { name: /^YCbCr Mode:/ })).toBeVisible();
	await expect(sep.locator('[data-handleid="out:green"]')).toHaveCount(1);
});

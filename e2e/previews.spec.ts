/* Asset previews (docs/library/assets.md#previews): Generate Preview draws the open workflow's
   nodes as its picture, named in its metadata as one undo step, and the Resource Manager's tile
   shows it; Clear Preview goes back to the icon. */

import { expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

test('Generate Preview draws the workflow as its asset’s picture, undoably', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await sidebar.getByRole('tab', { name: 'Workflow' }).click();
	if (!(await sidebar.getByRole('button', { name: 'Clear Asset' }).isVisible())) {
		await sidebar.getByRole('button', { name: 'Mark as Asset' }).click();
		await undoable(page, 'Mark as Asset');
	}
	const preview = sidebar.getByRole('group', { name: 'Preview' });
	const picture = preview.getByRole('img', { name: 'Preview' });
	await expect(picture).toHaveCount(0);

	await preview.getByRole('button', { name: /^Generate Preview/ }).click();
	await expect(picture).toHaveAttribute('src', /^\/api\/previews\/preview-[0-9a-f]+\.webp$/);
	// The engine kept it as a WebP it serves.
	const src = (await picture.getAttribute('src'))!;
	const served = await page.request.get(src);
	expect(served.ok()).toBe(true);
	expect(served.headers()['content-type']).toBe('image/webp');

	await undoable(page, 'Change Asset');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(picture).toHaveCount(0);
	await page.keyboard.press('Control+Shift+z');
	await expect(picture).toHaveAttribute('src', src);

	await preview.getByRole('button', { name: /^Clear Preview/ }).click();
	await expect(picture).toHaveCount(0);
});

/* Move to New Workflow (docs/graph/groups.md#move-to-new-workflow): a group instance's right-click
   saves the workflow, moves the group into a new one and links it, as one undo step. */

import { expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

test('a group moves to a new workflow, linked where it was, and undo brings it back (E72)', async ({ page, request }) => {
	await openLayout(page);
	await page.locator('.svelte-flow__node[data-id="join"]').click();
	await overCanvas(page);
	await page.keyboard.press('Control+g');
	await page.keyboard.press('Control+Tab');
	const instance = page.locator('.svelte-flow__node').filter({ hasText: 'NodeGroup' });
	await instance.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Move to New Workflow…' }).click();

	const dialog = page.getByRole('dialog', { name: 'Move to New Workflow' });
	await expect(dialog.getByRole('textbox', { name: 'Name' })).toHaveValue('NodeGroup');
	await dialog.getByRole('textbox', { name: 'Name' }).fill('Joiner');
	await dialog.getByRole('textbox', { name: 'Description' }).fill('Joins three texts');
	await dialog.getByRole('textbox', { name: 'Description' }).blur();
	await dialog.getByRole('button', { name: 'Move' }).click();
	await expect(dialog).toHaveCount(0);

	// Saved: the new workflow, an asset, and Text Basics linking it.
	await expect.poll(async () => (await (await request.get('/api/workflows')).json()).map((w: { name: string }) => w.name)).toContain('Joiner');
	const assets = (await (await request.get('/api/assets')).json()).assets as { key: string; name: string; description: string }[];
	const joiner = assets.find((a) => a.name === 'Joiner')!;
	expect(joiner.description).toBe('Joins three texts');
	const basics = await (await request.get('/api/workflows/default-text-basics')).json();
	expect(Object.keys(basics.groups)).toContain(joiner.key);
	await expect(page.locator('.svelte-flow__node').filter({ hasText: 'Joiner' })).toHaveCount(1);

	// One undo step: the local group again, unsaved.
	await undoable(page, 'Move to New Workflow');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(instance).toHaveCount(1);
	await expect(page.locator('.svelte-flow__node').filter({ hasText: 'Joiner' })).toHaveCount(0);
});

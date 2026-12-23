/* Undo and redo (docs/editors/window/saving-and-undo.md#undo): the node editor's own, and the
   window's history for changes made through the engine. */

import { addNode, expect, menu, openLayout, overCanvas, test, undoable } from './fixtures.ts';

test('undoes and redoes adding a node', async ({ page }) => {
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	// Text Basics' links are drawn once its nodes are, so they're all there to count.
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	const before = await nodes.count();

	await addNode(page, 'Math');
	await expect(nodes).toHaveCount(before + 1);
	await undoable(page, 'Add Node');
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+z');
	await expect(nodes).toHaveCount(before);
	await page.keyboard.press('Control+Shift+z');
	await expect(nodes).toHaveCount(before + 1);
});

test('undoes and redoes adding a task from the Edit menu', async ({ page, request }) => {
	const titles = async () =>
		(await (await request.get('/api/tasks')).json()).lists.flatMap(
			(l: { tasks: { title: string }[] }) => l.tasks.map((t) => t.title)
		);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	const add = page.getByPlaceholder(/^Add a task/);
	await add.fill('Water the plants');
	await add.press('Enter');
	await expect.poll(titles).toContain('Water the plants');

	await menu(page, 'Edit', /^Undo New Task\b/);
	await expect.poll(titles).not.toContain('Water the plants');
	await menu(page, 'Edit', /^Redo New Task\b/);
	await expect.poll(titles).toContain('Water the plants');
});

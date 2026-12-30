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

test('undo inside a group keeps the links outside to the output it brings back', async ({ page }) => {
	await openLayout(page);
	const edges = page.locator('.svelte-flow__edge');
	await expect(edges).toHaveCount(6);
	await page.locator('.svelte-flow__node[data-id="join"]').click();
	await overCanvas(page);
	// Ctrl+G groups Join and enters the group; its output is linked to outside.
	await page.keyboard.press('Control+g');
	const inside = page.locator('.svelte-flow__node[data-id="join"]');
	await expect(inside).toBeVisible();
	await expect(edges).toHaveCount(4);
	// A step of its own, apart from the grouping.
	await page.waitForTimeout(400);

	await page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Group' }).click();
	const rows = sidebar.getByRole('tree', { name: 'Interface' }).getByRole('treeitem');
	const count = await rows.count();
	await rows.first().click();
	await sidebar.getByRole('button', { name: 'Remove', exact: true }).click();
	await expect(rows).toHaveCount(count - 1);
	await expect(edges).toHaveCount(3);
	await undoable(page, 'Unlink');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(rows).toHaveCount(count);
	await expect(edges).toHaveCount(4);

	// Outside, the link from the group's output is there again.
	await page.keyboard.press('Control+Tab');
	await expect(inside).toHaveCount(0);
	await expect(edges).toHaveCount(6);
});

test('redoing Ctrl+G goes back into the group it made', async ({ page }) => {
	await openLayout(page);
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	await page.locator('.svelte-flow__node[data-id="join"]').click();
	await overCanvas(page);
	await page.keyboard.press('Control+g');
	const exit = page.getByText('Exit group');
	await expect(exit).toBeVisible();
	await undoable(page, 'Make Group');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(exit).toHaveCount(0);
	await page.keyboard.press('Control+Shift+z');
	await expect(exit).toBeVisible();
	await expect(page.locator('.svelte-flow__node[data-id="join"]')).toBeVisible();
});

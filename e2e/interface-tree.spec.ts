/* The sidebar's Workflow tab lists the interface as one tree (docs/graph/groups.md#the-interface):
   + adds an Input, an Output or a Panel, the selected item's settings below, − removes, dragging
   reorders and puts a socket in a panel, right-click duplicates and deletes, an input can be
   Optional (E150), and links follow sockets by id through a rename and a reorder (E92). */

import { expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

test('the interface is one tree: add, select, rename, drag, duplicate, delete (E92)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Workflow' }).click();
	const tree = sidebar.getByRole('tree', { name: 'Interface' });
	const rows = tree.getByRole('treeitem');
	const row = (name: string) => tree.getByRole('treeitem', { name, exact: true });
	const linked = page.locator('.svelte-flow__edge-interaction[aria-label="Link from Change Case to Output"]');
	const add = async (item: string) => {
		await sidebar.getByRole('button', { name: 'Add', exact: true }).click();
		await page.getByRole('menuitem', { name: item, exact: true }).click();
	};

	// Text Basics has one output, selected to start with, its settings below.
	await expect(rows).toHaveText(['Text']);
	await expect(row('Text')).toHaveAttribute('aria-selected', 'true');
	const socket = sidebar.getByRole('group', { name: 'Socket settings' });
	await expect(socket.getByRole('textbox', { name: 'Name' })).toHaveValue('Text');

	// + › Input: selected, named in its settings.
	await add('Input');
	await expect(row('Input')).toHaveAttribute('aria-selected', 'true');
	await socket.getByRole('textbox', { name: 'Name' }).fill('Speed');
	await expect(row('Speed')).toBeVisible();
	// An input can be Optional, for a tool's model to leave out (E150); an output can't.
	const optional = socket.getByRole('checkbox', { name: 'Optional' });
	await socket.locator('label', { has: page.getByRole('checkbox', { name: 'Optional' }) }).click();
	await expect(optional).toBeChecked();
	// With a default it may be left out already: ticked, and not to be changed.
	await socket.getByRole('combobox', { name: /^Type/ }).click();
	await page.getByRole('option', { name: 'String', exact: true }).click();
	await expect(optional).toBeEnabled();
	const value = socket.getByRole('textbox', { name: 'Value' });
	await value.fill('fast');
	await value.press('Tab');
	await expect(optional).toBeDisabled();
	await expect(optional).toBeChecked();
	// + › Output goes with the outputs, above the inputs.
	await add('Output');
	await expect(optional).toHaveCount(0);
	await expect(rows).toHaveText(['Text', 'Output', 'Speed']);
	// + › Panel, with its own settings.
	await add('Panel');
	await expect(row('Panel')).toHaveAttribute('aria-selected', 'true');
	await expect(sidebar.getByRole('group', { name: 'Panel settings' }).getByRole('textbox', { name: 'Name' })).toHaveValue('Panel');

	// Dragged onto the panel's middle, Speed goes inside it.
	await row('Speed').dragTo(row('Panel'));
	await expect(rows).toHaveText(['Text', 'Output', 'Panel', 'Speed']);
	await expect(row('Speed')).toHaveAttribute('aria-level', '2');
	// Dragged onto Text's top, Output goes before it; the link to Text stays.
	const box = (await row('Text').boundingBox())!;
	await row('Output').dragTo(row('Text'), { targetPosition: { x: box.width / 2, y: 2 } });
	await expect(rows).toHaveText(['Output', 'Text', 'Panel', 'Speed']);
	await expect(linked).toHaveCount(1);
	// Renamed in place, Text keeps its link too.
	await row('Text').dblclick();
	const field = tree.getByRole('textbox', { name: 'Socket name' });
	await field.fill('Result');
	await field.press('Enter');
	await expect(rows).toHaveText(['Output', 'Result', 'Panel', 'Speed']);
	await expect(linked).toHaveCount(1);

	// Right-click: Duplicate puts a copy after it, in its panel; Delete removes one.
	await row('Speed').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Duplicate' }).click();
	await expect(rows).toHaveText(['Output', 'Result', 'Panel', 'Speed', 'Speed']);
	await expect(rows.nth(4)).toHaveAttribute('aria-level', '2');
	await expect(rows.nth(4)).toHaveAttribute('aria-selected', 'true');
	await rows.nth(4).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete' }).click();
	await expect(rows).toHaveText(['Output', 'Result', 'Panel', 'Speed']);

	// − removes the selected item; the Output node loses its socket. Undo brings it back.
	// Edits less than 300 ms apart are one undo step (open-workflow.svelte.ts's commit delay), and
	// this test is that quick: let the edits so far settle into a step before Remove makes its own.
	await page.waitForTimeout(400);
	await row('Output').click();
	await sidebar.getByRole('button', { name: 'Remove', exact: true }).click();
	await expect(rows).toHaveText(['Result', 'Panel', 'Speed']);
	await expect(page.locator('.svelte-flow__node[data-id="out"] [data-handleid^="in:so"]')).toHaveCount(0);
	await page.waitForTimeout(400);
	await undoable(page, 'Change Interface');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(rows).toHaveText(['Output', 'Result', 'Panel', 'Speed']);
	await expect(linked).toHaveCount(1);
});

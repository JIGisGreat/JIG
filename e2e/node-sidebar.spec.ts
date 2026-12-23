/* The sidebar's Node tab (docs/editors/node-editor/header-and-sidebar.md#toolbar-and-sidebar): a
   node's properties and input values through its own widgets, linked inputs greyed out, and the
   Label and colour fields. */

import type { Page } from '@playwright/test';
import { addNode, expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

const node = (page: Page, id: string) => page.locator(`.svelte-flow__node[data-id="${id}"]`);
const sidebar = (page: Page) => page.getByRole('complementary', { name: 'Sidebar' }).first();

/** Open the sidebar and select node `id` by its header. */
async function select(page: Page, id: string): Promise<void> {
	if (!(await sidebar(page).isVisible())) {
		await overCanvas(page);
		await page.keyboard.press('n');
	}
	await node(page, id).locator('.gn-header').click();
}

test("the sidebar edits an input's value as the node's widget does, one undo step", async ({ page }) => {
	await openLayout(page);
	await select(page, 'a');
	const field = sidebar(page).getByRole('textbox', { name: 'String' });
	await expect(field).toHaveValue('JIG');
	await field.fill('Hello');
	await field.blur();
	await expect(node(page, 'a').getByRole('textbox')).toHaveValue('Hello');

	await undoable(page, 'Change Value');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(node(page, 'a').getByRole('textbox')).toHaveValue('JIG');
});

test('a linked input is greyed out and names what feeds it, which a click selects', async ({ page }) => {
	await openLayout(page);
	await select(page, 'case');
	const link = sidebar(page).getByRole('button', { name: 'String: linked from Join Strings › String' });
	await expect(link).toBeVisible();
	// The linked widget can't be used.
	await expect(sidebar(page).locator('.nv-linked')).toHaveAttribute('inert', '');
	await link.click();
	await expect(node(page, 'join')).toHaveClass(/selected/);
	await expect(node(page, 'case')).not.toHaveClass(/selected/);
});

test("a structural property is changed in the sidebar and the node's sockets follow", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Switch');
	const sw = page.locator('.svelte-flow__node').filter({ hasText: 'Switch' }).last();
	await expect(sw.getByRole('slider', { name: 'False' })).toBeVisible();
	await select(page, (await sw.getAttribute('data-id'))!);

	await sidebar(page).getByRole('combobox', { name: 'Type: Float' }).click();
	await page.getByRole('option', { name: 'String', exact: true }).click();
	await expect(sw.getByRole('textbox', { name: 'False' })).toBeVisible();
	await expect(sidebar(page).getByRole('textbox', { name: 'False' })).toBeVisible();
});

test("the Label field is empty until a label is set, and the colour swatch shows the header's colour", async ({ page }) => {
	await openLayout(page);
	await select(page, 'case');
	const label = sidebar(page).getByRole('textbox', { name: 'Label' });
	await expect(label).toHaveValue('');
	await expect(label).not.toHaveAttribute('placeholder', /.+/);

	// Change Case is a Text node: its swatch is the Text category's colour, not a stand-in grey.
	const swatch = sidebar(page).locator('.clw-swatch');
	const colours = await swatch.evaluate((el) => {
		const probe = document.createElement('span');
		probe.style.color = 'var(--ne-header-text)';
		document.body.append(probe);
		const want = getComputedStyle(probe).color;
		probe.remove();
		return { got: getComputedStyle(el).backgroundColor, want };
	});
	expect(colours.got).toBe(colours.want);
});

test("an Update node's fields are picked on the node or in the sidebar, each a socket with its own widget", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Update Task');
	const update = page.locator('.svelte-flow__node').filter({ hasText: 'Update Task' }).last();
	await select(page, (await update.getAttribute('data-id'))!);

	await sidebar(page).getByRole('button', { name: 'Add to Fields' }).click();
	await page.getByRole('menuitem', { name: 'Due' }).click();
	// Due's calendar, as Create Task's Due has.
	await expect(update.getByRole('button', { name: 'Choose Due', exact: true })).toBeVisible();
	// A field is picked once: the menu offers the rest.
	await sidebar(page).getByRole('button', { name: 'Add to Fields' }).click();
	await expect(page.getByRole('menuitem', { name: 'Title' })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Due' })).toHaveCount(0);
	await page.keyboard.press('Escape');

	await sidebar(page).getByRole('button', { name: 'Remove Due' }).click();
	await expect(update.getByRole('button', { name: 'Choose Due', exact: true })).toHaveCount(0);

	// The node offers them too, under its picked fields.
	await update.getByRole('button', { name: 'Add Field' }).click();
	await page.getByRole('menuitem', { name: 'Status' }).click();
	await expect(update.getByRole('combobox', { name: /^Status/ })).toBeVisible();
	await expect(sidebar(page).getByRole('button', { name: 'Remove Status' })).toBeVisible();
});

test("a long description is led by its first sentence, the rest and its sockets' folded", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Format String');
	await overCanvas(page);
	await page.keyboard.press('n');
	const tab = sidebar(page);
	await expect(tab.locator('.np-description')).toHaveText(/^Text with values filled in: .* replaced by its value\.$/);
	await expect(tab.locator('.np-description code')).toHaveText('{name}');

	// Folded until opened: the whole description, then each input's name, type and description.
	const description = tab.getByText('for a brace itself');
	await expect(description).toBeHidden();
	await tab.locator('summary', { hasText: 'Description' }).click();
	await expect(description).toBeVisible();
	await tab.locator('summary', { hasText: 'Inputs' }).click();
	await expect(tab.locator('.np-socket', { hasText: 'Format' })).toContainText('String');
	await expect(tab.locator('.np-socket-about').first()).toContainText('where each input goes');

	// Kept open as another node is selected.
	await select(page, 'a');
	await expect(tab.locator('details', { hasText: 'Inputs' })).toHaveAttribute('open', '');
});

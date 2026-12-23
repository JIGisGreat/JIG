/* The Layout Editor's layout list (docs/editors/layout-editor/the-editor.md): a container
   folds its components away, several are selected, and right-clicking one in the list or on the
   canvas acts on every selected; empty space in the list offers Add; Add has a submenu per group and
   category (880d b67e abed). */

import { expect, openLayout, test } from './fixtures.ts';

test('folds a container and acts on several components from a right-click (880d b67e)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	await page.request.post('/api/layouts', {
		data: {
			name: 'Listed',
			components: [
				{ id: 'c', type: 'column' },
				{ id: 'one', type: 'text', parent: 'c', props: { text: s('One') } },
				{ id: 'two', type: 'text', parent: 'c', props: { text: s('Two') } },
				{ id: 'b', type: 'button', props: { label: s('Go') } },
				{ id: 'last', type: 'text', props: { text: s('Last') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Listed' }).click();

	const tree = page.getByRole('tree', { name: 'Components' });
	const row = (name: string) => tree.getByRole('treeitem', { name: new RegExp(name) });
	const order = () => tree.getByRole('treeitem').evaluateAll((rows) => rows.map((r) => `${r.getAttribute('aria-level')} ${r.textContent?.replace(/\s+/g, ' ').trim()}`));
	await expect.poll(order).toEqual(['1 Column', '2 Text One', '2 Text Two', '1 Button Go', '1 Text Last']);

	// The Column's arrow folds what's inside it, and opens it again.
	const column = row('^Column');
	await expect(column).toHaveAttribute('aria-expanded', 'true');
	await column.getByRole('button', { includeHidden: true }).first().click();
	await expect.poll(order).toEqual(['1 Column', '1 Button Go', '1 Text Last']);
	await column.getByRole('button', { includeHidden: true }).first().click();
	await expect.poll(order).toEqual(['1 Column', '2 Text One', '2 Text Two', '1 Button Go', '1 Text Last']);

	// Two selected, right-clicked: Move Out takes both, in order, as one step.
	await row('One').click();
	await row('Two').click({ modifiers: ['Control'] });
	await expect(tree.locator('[aria-selected="true"]')).toHaveCount(2);
	await row('Two').click({ button: 'right' });
	const menu = page.getByRole('menu', { name: '2 components' });
	await expect(menu.getByRole('menuitem', { name: /Move In/ })).toBeDisabled();
	await menu.getByRole('menuitem', { name: /Move Out/ }).click();
	await expect.poll(order).toEqual(['1 Column', '1 Text One', '1 Text Two', '1 Button Go', '1 Text Last']);
	// Moving them up once more, together, from the toolbar's button.
	await page.getByRole('button', { name: 'Move Up', exact: true }).click();
	await expect.poll(order).toEqual(['1 Text One', '1 Text Two', '1 Column', '1 Button Go', '1 Text Last']);
	await page.keyboard.press('Control+z');
	await expect.poll(order).toEqual(['1 Column', '1 Text One', '1 Text Two', '1 Button Go', '1 Text Last']);

	// Right-clicking the Button on the canvas selects it alone and offers the same; Delete.
	await page.locator('[data-wc="b"]').click({ button: 'right' });
	await page.getByRole('menu', { name: 'Button' }).getByRole('menuitem', { name: /Delete/ }).click();
	await expect.poll(order).toEqual(['1 Column', '1 Text One', '1 Text Two', '1 Text Last']);

	// The list's empty space offers Add, at the end.
	const box = (await tree.boundingBox())!;
	await tree.click({ button: 'right', position: { x: 20, y: box.height - 10 } });
	// Searched through, as Shift+A's is; a component found is shown with where it is.
	await page.keyboard.type('badge');
	await page.getByRole('menu', { name: 'Add' }).getByRole('menuitem', { name: /^Badge.*Display/ }).click();
	await expect.poll(order).toEqual(['1 Column', '1 Text One', '1 Text Two', '1 Text Last', '1 Badge']);
});

test('offers components by group, then category, and finds them by name (abed)', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Sorted', components: [] } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Sorted' }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	const order = () => tree.getByRole('treeitem').evaluateAll((rows) => rows.map((r) => r.textContent?.replace(/\s+/g, ' ').trim()));

	// The header's Add: Layout, Display and Controls, each with its categories.
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	const item = (name: string) => page.getByRole('menuitem', { name, exact: true });
	await expect(item('Layout')).toBeVisible();
	await expect(item('Display')).toBeVisible();
	await item('Controls').hover();
	for (const name of ['Actions', 'Text', 'Choice', 'Number', 'Date and Time', 'Files']) await expect(item(name)).toBeVisible();
	await item('Date and Time').hover();
	await expect(page.getByRole('menuitem', { name: /^Date(?! and)/ })).toBeVisible();
	await page.getByRole('menuitem', { name: /^Time\b/ }).click();
	await expect.poll(order).toEqual(['Time']);

	// Shift+A over the editor: searched, so typing finds a component in any submenu.
	const area = (await page.locator('[data-wc]').first().boundingBox())!;
	await page.mouse.move(area.x + area.width / 2, area.y + area.height / 2);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('column');
	await page.getByRole('menuitem', { name: /^Column.*Layout › Arrange/ }).click();
	await expect.poll(order).toEqual(['Time', 'Column']);
});

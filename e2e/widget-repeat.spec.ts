/* One for each item (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item): a
   Repeat draws another widget for each item of a list, the item's fields setting its parameters by
   name, those an item lacks bound in the sidebar; or the components inside it, bound to the item's
   fields (df22); and 500 items are drawn in good time (0b7e). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

async function entryWidget(page: Page): Promise<string> {
	const res = await page.request.post('/api/layouts', {
		data: {
			name: 'Entry',
			parameters: [
				{ id: 'title', name: 'Title', type: 'string', default: 'Untitled' },
				{ id: 'p2', name: 'Read By', type: 'string', default: 'nobody' }
			],
			components: [
				{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'title' } } },
				{ id: 'b', type: 'text', props: { text: { kind: 'param', param: 'p2' } } }
			]
		}
	});
	return ((await res.json()) as { key: string }).key;
}

async function showLayout(page: Page, name: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name }).click();
}

test('draws a widget for each item, its fields setting the parameters by name (0b7e)', async ({ page }) => {
	const entry = await entryWidget(page);
	const items = [{ title: 'First' }, { Title: 'Second', read_by: 'Ada' }, 'Third'];
	await page.request.post('/api/layouts', { data: { name: 'Feed', components: [{ id: 'r', type: 'repeat', widget: entry, props: { items: s(items) } }] } });
	await showLayout(page, 'Feed');

	const canvas = page.locator('.wv').first();
	for (const text of ['First', 'Second', 'Third', 'Ada']) await expect(canvas.getByText(text, { exact: true })).toBeVisible();
	await expect(canvas.getByText('nobody', { exact: true })).toHaveCount(2);

	// What an item doesn't have is bound in the sidebar; what it has stays its own.
	const tree = page.getByRole('tree', { name: 'Components' });
	await tree.getByRole('treeitem', { name: /Repeat\s*Entry/ }).click();
	await page.getByRole('textbox', { name: 'Read By' }).fill('Grace');
	await expect(canvas.getByText('Grace', { exact: true })).toHaveCount(2);
	await expect(canvas.getByText('Ada', { exact: true })).toBeVisible();

	// The Add menu offers it among Layout's, its widget chosen in the sidebar.
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Layout', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'Arrange' }).hover();
	await page.getByRole('menuitem', { name: 'Repeat' }).click();
	await expect(page.getByText('Nothing to repeat yet: add components inside it, or choose a widget in the sidebar.')).toBeVisible();
});

test('draws 500 items a batch at a time as they come near the view (0b7e)', async ({ page }) => {
	const entry = await entryWidget(page);
	const items = Array.from({ length: 500 }, (_, i) => ({ title: `Item ${i + 1}` }));
	await page.request.post('/api/layouts', {
		data: { name: 'Long Feed', components: [{ id: 'r', type: 'repeat', widget: entry, props: { items: s(items), direction: s('grid'), columns: s(2) } }] }
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();

	// The first batch at once, in good time (all 500 at once took about 430 ms).
	const started = Date.now();
	await page.getByRole('menuitem', { name: 'Long Feed' }).click();
	await expect(page.getByText('Item 40', { exact: true })).toBeAttached();
	const took = Date.now() - started;
	console.log(`The first 40 of 500 items drawn in ${took} ms`);
	expect(took).toBeLessThan(1000);
	await expect(page.getByText('Item 41', { exact: true })).toHaveCount(0);

	// The rest as the end of what's drawn comes near the view.
	for (let n = 40; n < 500; n += 40) await page.getByText(`Item ${n}`, { exact: true }).scrollIntoViewIfNeeded();
	await expect(page.getByText('Item 500', { exact: true })).toBeVisible();
});

test('repeats the components inside it, bound to the item’s fields (df22)', async ({ page }) => {
	const models = [{ name: 'llama3', size: '4 GB' }, { name: 'qwen', size: '9 GB' }];
	await page.request.post('/api/layouts', {
		data: {
			name: 'Models',
			components: [
				{ id: 'r', type: 'repeat', props: { items: s(models), direction: s('row') } },
				{ id: 'card', type: 'card', parent: 'r', props: { title: { kind: 'item', field: 'name' } } },
				{ id: 'sz', type: 'text', parent: 'card', props: { text: { kind: 'item', field: 'Size' } } }
			]
		}
	});
	await showLayout(page, 'Models');
	const canvas = page.locator('.wv').first();
	for (const text of ['llama3', 'qwen', '4 GB', '9 GB']) await expect(canvas.getByText(text, { exact: true })).toBeVisible();

	// A component inside it is edited in the first item, its binding chosen as Item.
	const tree = page.getByRole('tree', { name: 'Components' });
	await tree.getByRole('treeitem', { name: /Text/ }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByRole('textbox', { name: 'Text' })).toHaveValue('Size');
	await sidebar.getByRole('textbox', { name: 'Text' }).fill('name');
	await sidebar.getByRole('textbox', { name: 'Text' }).press('Enter');
	await expect(canvas.getByText('llama3', { exact: true })).toHaveCount(2);
	await expect(canvas.getByText('4 GB', { exact: true })).toHaveCount(0);

	// Its sidebar says it repeats its own components rather than a widget.
	await tree.getByRole('treeitem', { name: /Repeat/ }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Widget: Its Own Components' })).toBeVisible();
});

test('draws 500 items of its own components in good time (df22)', async ({ page }) => {
	const items = Array.from({ length: 500 }, (_, i) => ({ title: `Row ${i + 1}` }));
	await page.request.post('/api/layouts', {
		data: {
			name: 'Long Rows',
			components: [
				{ id: 'r', type: 'repeat', props: { items: s(items) } },
				{ id: 't', type: 'text', parent: 'r', props: { text: { kind: 'item', field: 'title' } } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	const started = Date.now();
	await page.getByRole('menuitem', { name: 'Long Rows' }).click();
	await expect(page.getByText('Row 40', { exact: true })).toBeAttached();
	const took = Date.now() - started;
	console.log(`The first 40 of 500 repeated components drawn in ${took} ms`);
	expect(took).toBeLessThan(1000);
	for (let n = 40; n < 500; n += 40) await page.getByText(`Row ${n}`, { exact: true }).scrollIntoViewIfNeeded();
	await expect(page.getByText('Row 500', { exact: true })).toBeVisible();
});

test('Item binds the item itself, so a list of names draws each name', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Names',
			components: [
				{ id: 'r', type: 'repeat', props: { items: s(['Ada', 'Grace']) } },
				{ id: 't', type: 'text', parent: 'r', props: { text: s('Hello') } }
			]
		}
	});
	await showLayout(page, 'Names');
	const canvas = page.locator('.wv').first();
	const tree = page.getByRole('tree', { name: 'Components' });
	await tree.getByRole('treeitem', { name: /Hello/ }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('button', { name: 'Where Text comes from' }).click();
	await page.getByRole('menuitem', { name: 'Item', exact: true }).click();
	for (const name of ['Ada', 'Grace']) await expect(canvas.getByText(name, { exact: true })).toBeVisible();
	await expect(tree.getByRole('treeitem', { name: /Text ← item/ })).toBeVisible();
});

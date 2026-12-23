/* A node as a data source (docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source):
   a widget shows what a node gives without a workflow holding only it, chosen in the Data tab, its
   inputs the node's own (df22). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('a node runs as a data source, chosen in the Data tab (df22)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Shout',
			sources: [{ id: 'up', name: 'Upper', node: 'text.case', update: 'load', inputs: { case: s('upper'), string: s('hello there') } }],
			components: [{ id: 't', type: 'text', props: { text: { kind: 'output', source: 'up', output: 'string' } } }]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Shout' }).click();

	// Shown, it runs as a workflow source would, and the Text shows what the node gave.
	const canvas = page.locator('.wv').first();
	await expect(canvas.getByText('HELLO THERE', { exact: true })).toBeVisible();

	// The Data tab says what it runs and offers the node's own inputs and outputs.
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Data' }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Runs a: Node' })).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: /^Node: .*Change Case/ })).toBeVisible();
	await expect(sidebar.getByText(/^String: bind a component/)).toBeVisible();

	// A new source runs a node chosen by name, from those that change nothing.
	await sidebar.getByRole('button', { name: 'Add Data Source' }).click();
	const added = sidebar.getByRole('combobox', { name: 'Runs a: Workflow' });
	await added.click();
	await page.getByRole('option', { name: 'Node', exact: true }).click();
	await sidebar.getByRole('combobox', { name: 'Node: Choose…' }).click();
	const search = page.getByRole('searchbox', { name: 'Search Node' }).or(page.getByRole('textbox', { name: 'Search Node' }));
	// Only nodes that change nothing outside the run are offered.
	await search.fill('Save Text');
	await expect(page.getByRole('option', { name: /^File › Save Text/ })).toHaveCount(0);
	await search.fill('Change Case');
	await page.getByRole('option', { name: /Change Case/ }).click();
	await expect(sidebar.getByRole('combobox', { name: /^Node: .*Change Case/ }).last()).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: /^Case: / }).last()).toBeVisible();
});

test('a Select given objects for its options takes their value and name, never breaking the page (df22)', async ({ page }) => {
	const models = JSON.stringify([
		{ value: 'jig:llama3', name: 'Llama 3', size: 4 },
		{ value: 'jig:qwen', name: 'Qwen', size: 9 },
		{ size: 1 },
		{ size: 2 }
	]);
	const fromSource = { kind: 'output', source: 'm', output: 'value' };
	await page.request.post('/api/layouts', {
		data: {
			name: 'Pick a Model',
			sources: [{ id: 'm', name: 'Models', node: 'data.parse_json', update: 'load', inputs: { string: s(models) } }],
			components: [
				{ id: 'sel', type: 'select', props: { label: s('Model'), options: fromSource } },
				{ id: 'multi', type: 'multiselect', props: { label: s('Models'), options: fromSource } },
				{ id: 'shown', type: 'text', props: { text: { kind: 'control', component: 'sel' } } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Pick a Model' }).click();
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Edit', exact: true }).click();

	const at = (id: string) => page.locator(`[data-wc="${id}"]`);
	// Objects with nothing to show are left out, and the editor says so on each control.
	await expect(at('sel').getByText('2 options are left out', { exact: false })).toBeVisible();
	await at('sel').getByRole('combobox').click();
	await expect(page.getByRole('option')).toHaveText(['Llama 3', 'Qwen']);
	await page.getByRole('option', { name: 'Qwen' }).click();
	await expect(at('shown')).toHaveText('jig:qwen');

	await at('multi').getByRole('combobox').click();
	await expect(page.getByRole('listbox', { name: 'Models' }).getByRole('option', { name: 'Llama 3' })).toBeVisible();
	await page.keyboard.press('Escape');
});

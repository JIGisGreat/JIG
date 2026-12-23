/* Draft Description (docs/library/assets.md#drafting-a-description): the button beside an asset's
   description runs Describe Asset over it and puts the draft in the field as one undo step. The
   suite has no model, so Describe Asset is stood in for by a workflow that answers from the name
   and the content it's given. */

import { expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

const sock = (id: string, name: string) => ({ id, name, type: 'string', default: '', description: '' });

/** A Describe Asset that writes "<name>: <its first input>" without a model. */
const describer = {
	id: 'default-describe-asset',
	name: 'Describe Asset',
	root: 'root',
	groups: {
		root: {
			name: 'Describe Asset',
			interface: {
				inputs: [sock('kind', 'Kind'), sock('name', 'Name'), sock('description', 'Description'), sock('content', 'Content')],
				outputs: [sock('description', 'Description')]
			},
			nodes: [
				{ id: 'in', type: 'core.group_input' },
				{ id: 'cut', type: 'text.slice', values: { position: 0, length: 9 } },
				{
					id: 'say',
					type: 'text.format',
					values: { format: '{name} has {content}' },
					items: { items: [{ id: 'it_name', name: 'name', type: 'string' }, { id: 'it_content', name: 'content', type: 'string' }] }
				},
				{ id: 'out', type: 'core.group_output' }
			],
			links: [
				{ id: 'l1', from: ['in', 'name'], to: ['say', 'it_name'] },
				{ id: 'l2', from: ['in', 'content'], to: ['cut', 'string'] },
				{ id: 'l3', from: ['cut', 'string'], to: ['say', 'it_content'] },
				{ id: 'l4', from: ['say', 'string'], to: ['out', 'description'] }
			]
		}
	}
};

test('Draft Description fills an asset’s description from Describe Asset, undoably (5f02)', async ({ page, request }) => {
	await openLayout(page);
	expect((await request.put('/api/workflows/default-describe-asset', { data: describer })).ok()).toBe(true);
	await overCanvas(page);
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await sidebar.getByRole('tab', { name: 'Workflow' }).click();
	if (!(await sidebar.getByRole('button', { name: 'Clear Asset' }).isVisible())) {
		await sidebar.getByRole('button', { name: 'Mark as Asset' }).click();
		await undoable(page, 'Mark as Asset');
	}
	const asset = sidebar.getByRole('group', { name: 'Asset' });
	const field = asset.getByRole('textbox', { name: 'Description', exact: true });
	const before = await field.inputValue();

	await asset.getByRole('button', { name: 'Draft Description' }).click();
	// The open document's name and its content, as text: its inputs first.
	await expect(field).toHaveValue(/^Text Basics has (Inputs:|Outputs:|Nodes:)/);

	await undoable(page, 'Change Asset');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(field).toHaveValue(before);
});

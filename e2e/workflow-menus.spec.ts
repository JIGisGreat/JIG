/* A workflow's menus offered without a run (E90): a dashboard's form draws a Group Input that
   reaches a menu as a menu of its options, and a Layout's Select bound to a data source's menu
   (Data Menu) lists them before the source has run, in the Layout Editor and on a dashboard. */

import { expect, openLayout, test, type Page } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

/** "Cased": Change Case of its Text, its Case a Group Input linked to the node's menu. */
async function savedWorkflow(page: Page): Promise<string> {
	const { version } = (await (await page.request.get('/api/workflows/default-text-basics')).json()) as { version: number };
	const doc = {
		id: 'cased',
		name: 'Cased',
		version,
		root: 'root',
		groups: {
			root: {
				name: 'Cased',
				interface: {
					inputs: [
						{ id: 'key', name: 'Case', type: 'enum', default: 'upper' },
						{ id: 'text', name: 'Text', type: 'string', default: 'hi' }
					],
					outputs: [{ id: 'out', name: 'Out', type: 'string' }]
				},
				nodes: [
					{ id: 'in', type: 'core.group_input' },
					{ id: 'case', type: 'text.case' },
					{ id: 'out', type: 'core.group_output' }
				],
				links: [
					{ id: 'l1', from: ['in', 'key'], to: ['case', 'case'] },
					{ id: 'l2', from: ['in', 'text'], to: ['case', 'string'] },
					{ id: 'l3', from: ['case', 'string'], to: ['out', 'out'] }
				]
			}
		}
	};
	expect((await page.request.put('/api/workflows/cased', { data: doc })).ok()).toBe(true);
	return 'lib:cased:root';
}

/** Runs the page starts, by their paths. */
function runsOf(page: Page): string[] {
	const runs: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push(new URL(r.url()).pathname);
	});
	return runs;
}

async function showDashboard(page: Page, name: string, area = 'Node Editor'): Promise<void> {
	await page.getByRole('button', { name: `Editor type: ${area}` }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name }).click();
}

test("a dashboard's workflow form draws a menu input as a menu of its options (E90)", async ({ page }) => {
	const key = await savedWorkflow(page);
	await page.request.post('/api/dashboards', {
		data: { name: 'Menus', placements: [{ id: 'f', source: key, x: 0, y: 0, w: 4, h: 4, inputs: true }] }
	});
	const runs = runsOf(page);
	await openLayout(page);
	await showDashboard(page, 'Menus');

	const field = page.getByRole('combobox', { name: 'Case: Upper' });
	await expect(field).toBeEnabled();
	await field.click();
	await expect(page.getByRole('option')).toHaveText(['Upper', 'Lower', 'Title', 'Sentence']);
	await page.getByRole('option', { name: 'Title' }).click();
	await expect(page.getByRole('combobox', { name: 'Case: Title' })).toBeVisible();
	expect(runs).toEqual([]);
});

test("a Select bound to a data source's menu lists its options before any run (E90)", async ({ page }) => {
	const key = await savedWorkflow(page);
	const widget = (await (
		await page.request.post('/api/layouts', {
			data: {
				name: 'Pick a Case',
				sources: [{ id: 'src', name: 'Cased', workflow: key, update: 'manual', inputs: { key: { kind: 'control', component: 'sel' } } }],
				components: [
					{ id: 'sel', type: 'select', props: { label: s('Case'), options: { kind: 'options', source: 'src', input: 'key' } } },
					{ id: 'shown', type: 'text', props: { text: { kind: 'control', component: 'sel' } } }
				]
			}
		})
	).json()) as { key: string };
	await page.request.post('/api/dashboards', {
		data: { name: 'Picked', placements: [{ id: 'w', source: widget.key, x: 0, y: 0, w: 4, h: 4 }] }
	});
	const runs = runsOf(page);
	await openLayout(page);

	// In the Layout Editor, the binding names the source's menu, and the Select lists its options.
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Pick a Case' }).click();
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Edit', exact: true }).click();
	const editing = page.locator('[data-wc="sel"]').first();
	await editing.getByRole('combobox').click();
	await expect(page.getByRole('option')).toHaveText(['Upper', 'Lower', 'Title', 'Sentence']);
	await page.keyboard.press('Escape');
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /Select/ }).first().click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Component' }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Options: Cased › Case' })).toBeVisible();

	// On a dashboard in its place, from the widget as it's listed, the same, and a choice is the
	// option's value.
	await showDashboard(page, 'Picked', 'Layout Editor');
	await expect(page.locator('[data-wc="sel"]')).toHaveCount(1);
	const placed = page.locator('[data-wc="sel"]').first();
	await placed.getByRole('combobox').click();
	await expect(page.getByRole('option')).toHaveText(['Upper', 'Lower', 'Title', 'Sentence']);
	await page.getByRole('option', { name: 'Lower' }).click();
	await expect(page.locator('[data-wc="shown"]').first()).toHaveText('lower');
	expect(runs).toEqual([]);
});

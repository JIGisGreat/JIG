/* Mark as Asset and Clear Asset in every place, for every kind that can be one
   (docs/library/assets.md#assets, 2310): the Resource Manager's Resource menu, right-click and
   sidebar, and each kind's own editor's header menu and sidebar, with the Agents list's and a
   group instance's right-click. Each place is used twice, so both items are, and each must
   change the asset. */

import { expect, openLayout, overCanvas, test } from './fixtures.ts';
import type { APIRequestContext, Locator, Page } from '@playwright/test';

type Item = 'Mark as Asset' | 'Clear Asset';

async function showEditor(page: Page, editor: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: editor, exact: true }).click();
	await expect(page.getByRole('toolbar', { name: `${editor} header` })).toBeVisible();
}

/** Whether the engine has it as an asset, by name. */
async function isAsset(request: APIRequestContext, name: string): Promise<boolean> {
	const { resources } = (await (await request.get('/api/resources')).json()) as { resources: { name: string; asset: boolean }[] };
	const r = resources.find((x) => x.name === name);
	if (!r) throw new Error(`no resource “${name}”`);
	return r.asset;
}

/** Use a place twice, with whichever item it offers, and check each time that it flipped. */
async function flips(state: () => Promise<boolean>, act: (item: Item) => Promise<void>): Promise<void> {
	for (let i = 0; i < 2; i++) {
		const was = await state();
		await act(was ? 'Clear Asset' : 'Mark as Asset');
		await expect.poll(state).toBe(!was);
	}
}

/** Pick an item from a header menu. */
async function fromMenu(page: Page, header: Locator, menu: string, item: Item): Promise<void> {
	await header.getByRole('button', { name: menu, exact: true }).click();
	await page.getByRole('menuitem', { name: new RegExp(`^${item}`) }).click();
}

/** Right-click something and pick an item. */
async function fromRightClick(page: Page, target: Locator, item: Item): Promise<void> {
	await target.click({ button: 'right' });
	await page.getByRole('menuitem', { name: new RegExp(`^${item}`) }).click();
}

/** The area's sidebar, opened with N if it's closed. */
async function sidebar(page: Page, header: Locator): Promise<Locator> {
	const side = page.getByRole('complementary', { name: 'Sidebar' }).first();
	if (!(await side.isVisible())) {
		await header.hover();
		await page.keyboard.press('n');
	}
	await expect(side).toBeVisible();
	return side;
}

/** One of each kind besides the open Text Basics: a saved workflow no editor shows, an agent, a
    dashboard and a widget. */
async function makeOneOfEach(request: APIRequestContext): Promise<void> {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	expect((await request.put('/api/workflows/spare', { data: { ...doc, id: 'spare', name: 'Spare Workflow' } })).ok()).toBe(true);
	// Text Basics saved again, so it stays the most recent: what a node editor opens by default. A
	// save that changes nothing isn't written (docs/architecture/logging.md#saves), so it moves a node.
	const moved = structuredClone(doc);
	moved.groups[moved.root].nodes[0].position[0] += 1;
	expect((await request.put('/api/workflows/default-text-basics', { data: moved })).ok()).toBe(true);
	expect((await request.post('/api/agents', { data: { name: 'Spare Agent' } })).ok()).toBe(true);
	expect((await request.post('/api/dashboards', { data: { name: 'Spare Dashboard' } })).ok()).toBe(true);
	expect((await request.post('/api/layouts', { data: { name: 'Spare Widget' } })).ok()).toBe(true);
}

test('the Resource Manager marks and clears every kind from its menu, right-click and sidebar (2310)', async ({ page, request }) => {
	await makeOneOfEach(request);
	await showEditor(page, 'Resource Manager');
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });
	const side = await sidebar(page, header);
	const grid = page.getByRole('listbox', { name: 'Resources' });

	for (const name of ['Spare Workflow', 'Spare Agent', 'Spare Dashboard', 'Spare Widget']) {
		const card = grid.getByRole('option').filter({ hasText: name });
		await card.click();
		const state = () => isAsset(request, name);
		await flips(state, (item) => fromMenu(page, header, 'Resource', item));
		await flips(state, (item) => fromRightClick(page, card, item));
		await flips(state, (item) => side.getByRole('button', { name: item }).click());
	}
});

test('the Agents editor marks and clears from its menu, its list and its sidebar (2310)', async ({ page, request }) => {
	await makeOneOfEach(request);
	await showEditor(page, 'Agents');
	const header = page.getByRole('toolbar', { name: 'Agents header' });
	const row = page.getByRole('tree', { name: 'Agents' }).getByRole('treeitem', { name: /^Spare Agent/ });
	await row.click();
	const side = await sidebar(page, header);
	const state = () => isAsset(request, 'Spare Agent');
	await flips(state, (item) => fromMenu(page, header, 'Agent', item));
	await flips(state, (item) => fromRightClick(page, row, item));
	await flips(state, (item) => side.getByRole('button', { name: item }).click());
});

test('the Dashboard and Layout editors mark and clear from their menus and sidebars (2310)', async ({ page, request }) => {
	await makeOneOfEach(request);
	await showEditor(page, 'Dashboard');
	let header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: /^Spare Dashboard/ }).click();
	let state = () => isAsset(request, 'Spare Dashboard');
	await flips(state, (item) => fromMenu(page, header, 'Dashboard', item));
	let side = await sidebar(page, header);
	await flips(state, (item) => side.getByRole('button', { name: item }).click());

	await page.getByRole('button', { name: 'Editor type: Dashboard' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: /^Spare Widget/ }).click();
	side = await sidebar(page, header);
	await side.getByRole('tab', { name: 'Layout', exact: true }).click();
	// The Layout Editor's changes go to its draft, saved by hand: what the sidebar shows is the state.
	state = async () => side.getByRole('button', { name: 'Clear Asset' }).isVisible();
	await flips(state, (item) => fromMenu(page, header, 'Layout', item));
	await flips(state, (item) => side.getByRole('button', { name: item }).click());
});

test('the node editor marks and clears its workflow from the Node menu and the sidebar (2310)', async ({ page }) => {
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await overCanvas(page);
	const side = await sidebar(page, header);
	await side.getByRole('tab', { name: 'Workflow' }).click();
	// An edit of the open document, not saved yet: what the sidebar shows is the state.
	const state = async () => side.getByRole('button', { name: 'Clear Asset' }).isVisible();
	await flips(state, (item) => fromMenu(page, header, 'Node', item));
	await flips(state, (item) => side.getByRole('button', { name: item }).click());
});

test('right-clicking a group instance marks and clears its group, not the workflow (B32)', async ({ page }) => {
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await page.locator('.svelte-flow__node[data-id="join"]').click();
	await overCanvas(page);
	await page.keyboard.press('Control+g');
	await page.keyboard.press('Control+Tab');
	const instance = page.locator('.svelte-flow__node').filter({ hasText: 'NodeGroup' });
	// What the instance's menu offers is the state: Clear Asset while its group is one.
	const state = async () => {
		await instance.click({ button: 'right' });
		const marked = await page.getByRole('menuitem', { name: /^Clear Asset/ }).isVisible();
		await page.keyboard.press('Escape');
		return marked;
	};
	await flips(state, (item) => fromRightClick(page, instance, item));
	await fromRightClick(page, instance, 'Mark as Asset');
	// The workflow itself isn't marked, and inside, the group's sidebar shows it is.
	await header.getByRole('button', { name: 'Node', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: /^Mark as Asset/ })).toBeVisible();
	await page.keyboard.press('Escape');
	await instance.click();
	await overCanvas(page);
	await page.keyboard.press('Tab');
	const side = await sidebar(page, header);
	await side.getByRole('tab', { name: 'Group' }).click();
	await expect(side.getByRole('button', { name: 'Clear Asset' })).toBeVisible();
});

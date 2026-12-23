/* Finding one's way around a workflow (docs/editors/node-editor/README.md): the Add menu's layout
   with submenus, searched by a node's other words too, assets in their kind's menu, agents as Send
   to Agent nodes and files dragged in as the nodes the engine places them as (E14), output previews
   that fold and stay through later runs, and frames as bookmarks. */

import type { Page } from '@playwright/test';
import { expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

const node = (page: Page, id: string) => page.locator(`.svelte-flow__node[data-id="${id}"]`);
const header = (page: Page) => page.getByRole('toolbar', { name: 'Node Editor header' });
const sendToAgent = (page: Page) => page.locator('.svelte-flow__node').filter({ hasText: 'Send to Agent' });

async function openAdd(page: Page): Promise<void> {
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
}
const addMenu = (page: Page) => page.getByRole('menu', { name: 'Add', exact: true });
/** A domain's heading, shown whole while its domain is. */
const heading = (page: Page, name: string) => addMenu(page).getByRole('group', { name, exact: true });
/** What a search found, in order. */
const found = (page: Page) => addMenu(page).getByRole('group', { name: 'Search results' }).getByRole('menuitem');
const domain = (page: Page, name: string) => addMenu(page).getByRole('tab', { name, exact: true });

test("the Add menu shows a domain whole, its headings in columns, the node pointed at described, and a search result names its path", async ({ page }) => {
	await openLayout(page);
	await openAdd(page);
	await domain(page, 'AI').click();
	const skills = heading(page, 'Skills');
	await expect(skills.getByRole('menuitem', { name: 'Create Skill', exact: true })).toBeVisible();
	await expect(heading(page, 'Agents')).toBeVisible(); // every heading at once, no clicking in
	await skills.getByRole('menuitem', { name: 'Create Skill', exact: true }).hover();
	const details = addMenu(page).locator('.amd');
	await expect(details.getByText('AI › Skills', { exact: true })).toBeVisible();
	await expect(details.getByText('Outputs', { exact: true })).toBeVisible();

	// Hovering another domain shows it; Up and Down move between them, Right into the nodes.
	await domain(page, 'Logic').hover();
	await expect(heading(page, 'Zones')).toBeVisible();
	await page.keyboard.press('ArrowDown');
	await expect(heading(page, 'JSON')).toBeVisible();
	await page.keyboard.press('ArrowRight');
	await expect(addMenu(page).locator('.mega-item.is-active')).toHaveCount(1);
	const first = await addMenu(page).locator('.mega-item.is-active').innerText();
	await page.keyboard.press('Enter');
	await expect(page.locator('.svelte-flow__node').filter({ hasText: first.trim() })).not.toHaveCount(0);

	// It opens on the domain last shown.
	await openAdd(page);
	await expect(heading(page, 'JSON')).toBeVisible();
	await page.keyboard.type('Create Skill');
	await expect(page.getByRole('menuitem', { name: 'Create Skill AI › Skills' })).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(addMenu(page)).toHaveCount(0);

	// The header's Add opens it under the button, and closes it again.
	const add = header(page).getByRole('button', { name: 'Add', exact: true });
	await add.click();
	await expect(addMenu(page)).toBeVisible();
	await add.click();
	await expect(addMenu(page)).toHaveCount(0);
});

test('a search finds a node by its other words, those it names coming first (6373, 487d)', async ({ page }) => {
	await openLayout(page);
	await openAdd(page);
	await page.keyboard.type('folder exists');
	await expect(page.getByRole('menuitem', { name: 'File Info Documents › File' })).toBeVisible();
	await page.keyboard.press('Control+a');
	await page.keyboard.type('unzip');
	await expect(page.getByRole('menuitem', { name: 'Extract Documents › Archive' })).toBeVisible();
	await page.keyboard.press('Control+a');
	await page.keyboard.type('folder');
	await expect(found(page).first()).toHaveAccessibleName(/^(?!File Info).*Folder/);
	await expect(page.getByRole('menuitem', { name: 'File Info Documents › File' })).toBeVisible();
	await page.keyboard.press('Escape');

	const toolbar = page.getByRole('complementary', { name: 'Toolbar' }).first();
	if (!(await toolbar.isVisible())) {
		await overCanvas(page);
		await page.keyboard.press('t');
	}
	await toolbar.getByRole('searchbox').fill('unzip');
	await expect(toolbar.getByText('Extract', { exact: true })).toBeVisible();
});

test('the search is fuzzy, the closest first: letters in order and a typo find a node (f259)', async ({ page }) => {
	await openLayout(page);
	await openAdd(page);
	await page.keyboard.type('svtxt');
	await expect(found(page).first()).toHaveAccessibleName(/^Save Text/);
	await page.keyboard.press('Control+a');
	await page.keyboard.type('extarct');
	await expect(found(page).first()).toHaveAccessibleName(/^Extract/);
	await page.keyboard.press('Enter');
	await expect(page.locator('.svelte-flow__node').filter({ hasText: 'Extract' })).toBeVisible();
});

// The Agent field shows the agent's name for its key.
test('an agent is in the Add menu under AI › Agents, added as Send to Agent, and a prompt in no catalogue under Resources › Prompts', async ({ page, request }) => {
	await request.post('/api/agents', { data: { name: 'Helper' } });
	await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello {name}' } });
	// One filed in the catalogue named just like the AI domain, under its Assets heading.
	const filed = await (await request.post('/api/agents', { data: { name: 'Filed' } })).json();
	await request.put('/api/resources/catalogue', { data: { key: filed.key, catalogue: 'c0d3f1a2-0000-4000-8000-00000000a1a1' } });
	// And one in a catalogue named Resources, whose Assets heading is nodes: a heading of its own.
	const shelf = (await (await request.post('/api/catalogues', { data: { path: 'Resources' } })).json()).catalogue.id as string;
	const shelved = await (await request.post('/api/prompts', { data: { name: 'Shelved', template: 'Hi' } })).json();
	await request.put('/api/resources/catalogue', { data: { key: shelved.key, catalogue: shelf } });
	await openLayout(page);

	await openAdd(page);
	await domain(page, 'Resources').click();
	await expect(heading(page, 'Prompts').getByRole('menuitem', { name: 'Greeting', exact: true })).toBeVisible();
	await expect(heading(page, 'Resources').getByRole('menuitem', { name: 'Shelved', exact: true })).toBeVisible();
	await expect(heading(page, 'Assets').getByRole('menuitem', { name: 'Shelved', exact: true })).toHaveCount(0);
	// Still under Unassigned too, a heading in the domain of each one's kind.
	await expect(heading(page, 'Unassigned').getByRole('menuitem', { name: 'Greeting', exact: true })).toBeVisible();
	await domain(page, 'AI').click();
	await expect(heading(page, 'Unassigned').getByRole('menuitem', { name: 'Helper', exact: true })).toBeVisible();
	await expect(heading(page, 'Assets').getByRole('menuitem', { name: 'Filed', exact: true })).toBeVisible();
	await page.keyboard.press('Escape');

	// Listed in two menus, found once, where it's listed first.
	await openAdd(page);
	await page.keyboard.type('Greeting');
	await expect(page.getByRole('menuitem', { name: /^Greeting/ })).toHaveCount(1);
	await expect(page.getByRole('menuitem', { name: /^Greeting/ })).toHaveText(/Resources › Prompts/);
	await page.keyboard.press('Escape');
	await page.keyboard.press('Escape');

	await openAdd(page);
	await domain(page, 'AI').click();
	await heading(page, 'Agents').getByRole('menuitem', { name: 'Helper', exact: true }).click();
	await expect(sendToAgent(page)).toHaveCount(1);
	await expect(sendToAgent(page).getByRole('combobox', { name: 'Agent' })).toHaveValue('Helper');
});

test('an agent dragged from the Resource Manager onto the canvas adds a Send to Agent node (b5a7)', async ({ page, request }) => {
	await request.post('/api/agents', { data: { name: 'Helper' } });
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Info header' }).getByRole('button', { name: /^Editor type:/ }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();

	await page.getByRole('option', { name: /Helper/ }).dragTo(page.locator('.svelte-flow__pane').first(), { targetPosition: { x: 30, y: 30 } });
	await expect(sendToAgent(page)).toHaveCount(1);
	await expect(sendToAgent(page).getByRole('combobox', { name: 'Agent' })).toHaveValue('Helper');
});

test('a file or folder dragged from a File Browser adds the node the engine places it as (E14)', async ({ page, request }) => {
	await request.put('/api/files/text', { data: { path: 'docs/plan.md', text: 'Hi\n', overwrite: true } });
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Info header' }).getByRole('button', { name: /^Editor type:/ }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	const pane = page.locator('.svelte-flow__pane').first();

	// By its name: the rest of a row starts a box (docs/editors/window/area-header.md#selecting-many).
	await page.getByRole('option', { name: /docs/ }).getByText('docs', { exact: true }).dragTo(pane, { targetPosition: { x: 30, y: 30 } });
	const folder = page.locator('.svelte-flow__node').filter({ hasText: 'Load Folder' });
	await expect(folder.getByRole('textbox', { name: 'Folder' })).toHaveValue(/docs$/);

	await page.getByRole('option', { name: /docs/ }).dblclick();
	await page.getByRole('option', { name: /plan\.md/ }).getByText('plan.md', { exact: true }).dragTo(pane, { targetPosition: { x: 30, y: 200 } });
	const file = page.locator('.svelte-flow__node').filter({ hasText: 'Load File' });
	await expect(file.getByRole('textbox', { name: 'Folder' })).toHaveValue(/docs$/);
	await expect(file.getByRole('textbox', { name: 'File' })).toHaveValue('plan.md');
});

test("a Preview's value shows, and Run to Here's outputs fold to a line that opens", async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	// A Preview node's is open by default.
	await expect(node(page, 'view').locator('.gn-preview')).toContainText('JIG joins strings');

	await node(page, 'case').hover();
	await node(page, 'case').getByRole('button', { name: 'Run to here' }).click();
	const fold = node(page, 'case').locator('.gn-fold');
	await expect(fold).toContainText('String · JIG JOINS STRINGS');
	await expect(node(page, 'case').locator('.gn-reached')).toHaveCount(0);

	await fold.locator('summary').click();
	await expect(node(page, 'case').locator('.gn-reached')).toContainText('JIG JOINS STRINGS');
	await undoable(page, 'Toggle Node Preview');
});

test("Run to Here's outputs stay through later runs, brought up to date by those reaching the node", async ({ page }) => {
	await openLayout(page);
	const runTo = async (id: string) => {
		await node(page, id).hover();
		await node(page, id).getByRole('button', { name: 'Run to here' }).click();
	};
	const fold = (id: string) => node(page, id).locator('.gn-fold');
	await runTo('join');
	await expect(fold('join')).toContainText('String · JIG joins strings');
	await runTo('case');
	await expect(fold('case')).toContainText('String · JIG JOINS STRINGS');
	await expect(fold('join')).toContainText('String · JIG joins strings');

	await node(page, 'c').getByRole('textbox').fill('words');
	await runTo('case');
	await expect(fold('case')).toContainText('String · JIG JOINS WORDS');
	await expect(fold('join')).toContainText('String · JIG joins words');
	// A run that doesn't reach a node leaves what it shows.
	await runTo('b');
	await expect(fold('b')).toContainText('String · joins');
	await expect(fold('case')).toContainText('String · JIG JOINS WORDS');
});

test('Shift+H folds and opens the selected nodes\' previews, one undo step', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	const preview = node(page, 'view').locator('.gn-preview');
	await expect(preview).toBeVisible();

	await node(page, 'view').locator('.gn-header').click();
	await overCanvas(page);
	await page.keyboard.press('Shift+H');
	await expect(preview).toHaveCount(0);
	await expect(node(page, 'view').locator('.gn-fold')).toContainText('JIG joins strings');
	await undoable(page, 'Toggle Node Preview');

	await page.keyboard.press('Control+z');
	await expect(preview).toBeVisible();
});

test('frames are bookmarks: View › Go to Frame and the sidebar list them, and picking one selects it', async ({ page }) => {
	await openLayout(page);
	for (const id of ['a', 'case']) {
		await node(page, id).locator('.gn-header').click();
		await overCanvas(page);
		await page.keyboard.press('Control+j');
	}
	const frames = page.locator('.svelte-flow__node-frame');
	await expect(frames).toHaveCount(2);
	// Label the second "Output", selected by its corner.
	await frames.last().click({ position: { x: 6, y: 6 } });
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	if (!(await sidebar.isVisible())) {
		await overCanvas(page);
		await page.keyboard.press('n');
	}
	await sidebar.getByRole('textbox', { name: 'Label' }).fill('Output');
	await sidebar.getByRole('textbox', { name: 'Label' }).blur();
	await expect(frames.filter({ hasText: 'Output' })).toHaveCount(1);

	// Frames off screen aren't drawn, so the View tab's tree says which is selected.
	await sidebar.getByRole('tab', { name: 'View' }).click();
	const item = (name: string) => sidebar.getByRole('treeitem', { name });
	await expect(item('Output')).toHaveAttribute('aria-selected', 'true');

	await header(page).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Go to Frame', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Frame', exact: true }).click();
	await expect(item('Frame')).toHaveAttribute('aria-selected', 'true');
	await expect(item('Output')).toHaveAttribute('aria-selected', 'false');
	await expect(frames.filter({ hasNotText: 'Output' })).toHaveClass(/selected/);

	await item('Output').getByRole('button').click();
	await expect(item('Output')).toHaveAttribute('aria-selected', 'true');
	await expect(frames.filter({ hasText: 'Output' })).toHaveClass(/selected/);
});

test('the toolbar lists the Add menu as sections', async ({ page }) => {
	await openLayout(page);
	const toolbar = page.getByRole('complementary', { name: 'Toolbar' }).first();
	if (!(await toolbar.isVisible())) {
		await overCanvas(page);
		await page.keyboard.press('t');
	}
	await expect(toolbar.getByText('AI › Skills', { exact: true })).toBeVisible();
	await expect(toolbar.getByText('Utilities › Text › Find', { exact: true })).toBeVisible();
});

/* Projects in the window (docs/library/projects.md#being-in-a-project): the top bar's project
   selector, the window's requests carrying it, lists showing its own with All Projects for the
   rest, and the Runs In field. The engine's tests cover the rest. */

import { expect, openLayout, test } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

async function automationsEditor(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Automations', exact: true }).click();
}

/** The project selector, folded into its icon in the top bar until it's kept open: opened. */
async function projectSelector(page: Page) {
	const selector = page.getByRole('group', { name: 'Projects' });
	if (!(await selector.isVisible())) await page.getByRole('button', { name: 'Project', exact: true }).click();
	await expect(selector).toBeVisible();
	return selector;
}

const projects = async (request: APIRequestContext) =>
	(await (await request.get('/api/projects')).json()).projects as { key: string; name: string; keys: string[] }[];

const automations = async (request: APIRequestContext) =>
	(await (await request.get('/api/automations')).json()).automations as { id: string; name: string; project: string | null }[];

test("the project selector puts the window in a project: what's made joins it, lists show its own, All Projects the rest (F8d)", async ({ page, request }) => {
	await request.post('/api/automations', { data: { name: 'Outside', triggers: [] } });
	await automationsEditor(page);
	const row = (name: string) => page.locator('tbody tr').filter({ hasText: name });
	await expect(row('Outside')).toBeVisible();

	// Outside any project the footer and the selector show No Project; New makes one and puts the
	// window in it.
	const footer = page.locator('.sb-project');
	await expect(footer).toHaveText('No Project');
	const selector = await projectSelector(page);
	await expect(selector.getByRole('textbox', { name: 'Project name' })).toHaveAttribute('placeholder', 'No Project');
	await selector.getByRole('button', { name: 'New' }).click();
	const name = selector.getByRole('textbox', { name: 'Project name' });
	await expect(name).toHaveValue('Project');
	// Its name is selected to type over, as a new one is renamed at once (QA-122).
	await expect(name).toBeFocused();
	await page.keyboard.type('Pond');
	await name.press('Enter');
	await expect.poll(async () => (await projects(request)).map((p) => p.name)).toEqual(['Pond']);
	const pond = (await projects(request))[0];
	await expect(footer).toHaveText('Pond');
	// Kept open, it's in the top bar in place of its icon, until it's folded again.
	await selector.getByRole('button', { name: 'Keep Project Selector Open' }).click();
	await expect(page.getByRole('dialog', { name: 'Projects' })).toHaveCount(0);
	await expect(page.getByRole('toolbar', { name: 'Top bar' }).getByRole('group', { name: 'Projects' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Project', exact: true })).toHaveCount(0);
	await expect(row('Outside')).toHaveCount(0);

	// Made here, it joins the project and runs in it.
	const before = new Set((await automations(request)).map((a) => a.id));
	const header = page.getByRole('toolbar', { name: 'Automations header' });
	await header.getByRole('button', { name: 'New' }).click();
	await expect.poll(async () => (await automations(request)).length).toBe(before.size + 1);
	const made = (await automations(request)).find((a) => !before.has(a.id))!;
	expect(made.project).toBe(pond.key);
	await expect.poll(async () => (await projects(request))[0].keys).toContain(`automation:${made.id}`);
	await expect(page.locator('tbody tr')).toHaveCount(1);

	// Its sidebar's Runs In changes the project its runs run in, not the projects it's in.
	await page.getByRole('combobox', { name: 'Runs In: Pond' }).click();
	await page.getByRole('option', { name: 'No Project' }).click();
	await expect.poll(async () => (await automations(request)).find((a) => a.id === made.id)?.project).toBeNull();
	await expect(page.locator('tbody tr')).toHaveCount(1);

	// All Projects shows the rest.
	await header.getByRole('button', { name: 'Filter' }).click();
	await page.getByRole('dialog', { name: 'Filter' }).getByText('All Projects').click();
	await expect(row('Outside')).toBeVisible();
	await page.keyboard.press('Escape');

	// Its right-click adds one made elsewhere to the project, an undo step.
	const outside = (await automations(request)).find((a) => a.name === 'Outside')!;
	await row('Outside').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Add to' }).hover();
	await page.getByRole('menuitem', { name: 'Pond' }).click();
	await expect.poll(async () => (await projects(request))[0].keys).toContain(`automation:${outside.id}`);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await projects(request))[0].keys).not.toContain(`automation:${outside.id}`);

	// The window keeps its project when the page is loaded again; × leaves it. The layout may have
	// been saved with the Automations editor in place, or not yet.
	await page.goto('/');
	await page.getByRole('tab', { name: 'Layout' }).click();
	const kept = page.getByRole('toolbar', { name: 'Automations header' });
	await expect(kept.or(page.getByRole('toolbar', { name: 'Node Editor header' }))).toBeVisible();
	if (!(await kept.isVisible())) await automationsEditor(page);
	await projectSelector(page);
	await expect(selector.getByRole('textbox', { name: 'Project name' })).toHaveValue('Pond');
	await selector.getByRole('button', { name: 'Close project' }).click();
	await expect(selector.getByRole('textbox', { name: 'Project name' })).toHaveValue('');
	await expect(selector.getByRole('button', { name: 'Close project' })).toHaveCount(0);
	await expect(row('Outside')).toBeVisible();
	// Kept open, if the layout was saved with it so, it folds again.
	const fold = selector.getByRole('button', { name: 'Fold Project Selector' });
	if (await fold.isVisible()) await fold.click();
	else await page.keyboard.press('Escape');
	await expect(page.getByRole('dialog', { name: 'Projects' })).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Project', exact: true })).toBeVisible();

	// Folded, its browser opens over the pop-out, which stays while it's used, and picks one.
	await (await projectSelector(page)).getByRole('button', { name: 'Browse Projects' }).click();
	const browser = page.getByRole('menu', { name: 'Projects' });
	await browser.getByRole('textbox', { name: 'Search…' }).click();
	await expect(page.getByRole('dialog', { name: 'Projects' })).toBeVisible();
	await browser.getByRole('menuitem', { name: /Pond/ }).click();
	await expect(footer).toHaveText('Pond');

	// The footer's project is turned off from its right-click.
	await footer.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Project', exact: true }).click();
	await expect(footer).toHaveCount(0);
});

const collections = async (request: APIRequestContext) =>
	(await (await request.get('/api/projects?kind=collection')).json()).projects as { key: string; id: string; name: string; parents: string[]; keys: string[] }[];

test('collections in the Resource Manager: made, added to, shown, active for what’s made, and linked into another project (F8e)', async ({ page, request }) => {
	const spare = await (await request.post('/api/dashboards', { data: { name: 'Spare Dashboard' } })).json();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	const selector = await projectSelector(page);
	await selector.getByRole('button', { name: 'New' }).click();
	await expect.poll(async () => (await projects(request)).length).toBe(1);
	const pond = (await projects(request))[0];

	// A collection made from the project's row, named in place.
	const tree = page.getByRole('group', { name: 'Collections' });
	await tree.getByRole('treeitem').first().click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'New Collection' }).click();
	const field = tree.getByRole('textbox', { name: 'Collection name' });
	await field.fill('Fish');
	await field.press('Enter');
	await expect.poll(async () => (await collections(request)).map((c) => [c.name, c.parents])).toEqual([['Fish', [pond.key]]]);
	const fish = (await collections(request))[0];

	// Something outside the project, added to the collection from its right-click, joins both.
	// (A new collection is shown and active: the project's row shows the whole project again.)
	await tree.getByRole('treeitem').first().click();
	await page.getByRole('toolbar', { name: 'Resource Manager header' }).getByRole('button', { name: 'Filter', exact: true }).click();
	await page.getByRole('dialog', { name: 'Filter' }).getByText('All Projects').click();
	await page.keyboard.press('Escape');
	await list.getByRole('option').filter({ hasText: 'Spare Dashboard' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Add to' }).click();
	await page.getByRole('menuitem', { name: 'Fish' }).click();
	await expect.poll(async () => (await collections(request))[0].keys).toEqual([spare.key]);
	expect((await projects(request))[0].keys).toContain(spare.key);

	// Clicking it shows what's in it and makes it active: a widget made now joins it.
	await tree.getByRole('treeitem', { name: /Fish/ }).click();
	await expect(list.getByRole('option')).toHaveCount(1);
	await page.getByRole('group', { name: 'New' }).getByRole('button', { name: 'New Widget' }).click();
	await expect.poll(async () => (await collections(request))[0].keys.length).toBe(2);
	await expect(list.getByRole('option')).toHaveCount(2);

	// Out of the collection, still in the project.
	await list.getByRole('option').filter({ hasText: 'Spare Dashboard' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Remove from Collection' }).click();
	await expect.poll(async () => (await collections(request))[0].keys).not.toContain(spare.key);
	expect((await projects(request))[0].keys).toContain(spare.key);

	// Linked into a second project too, which then has what's in it.
	const lake = await (await request.post('/api/projects', { data: { name: 'Lake' } })).json();
	await tree.getByRole('treeitem', { name: /Fish/ }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Link to Project' }).click();
	await page.getByRole('menuitem', { name: 'Lake' }).click();
	await expect.poll(async () => (await collections(request))[0].parents).toEqual([pond.key, lake.key]);
	const inLake = (await projects(request)).find((p) => p.key === lake.key)!;
	expect(inLake.keys).toEqual((await collections(request))[0].keys);
	expect(fish.id).toBeTruthy();

	// The New buttons make one too, inside the collection shown.
	await tree.getByRole('treeitem', { name: /Fish/ }).click();
	await page.getByRole('group', { name: 'New' }).getByRole('button', { name: 'New Collection' }).click();
	await expect.poll(async () => (await collections(request)).find((c) => c.key !== fish.key)?.parents).toEqual([fish.key]);

	// Outside any project, every collection shows, under its project's row.
	await (await projectSelector(page)).getByRole('button', { name: 'Close project' }).click();
	await tree.getByRole('treeitem', { name: /Lake/ }).click();
	await expect(tree.getByRole('treeitem', { name: /Fish/ })).toHaveCount(1);
});

test('the Resource Manager lists projects as folders, and a collection inside another as a folder (E99)', async ({ page, request }) => {
	const pond = await (await request.post('/api/projects', { data: { name: 'Pond' } })).json();
	const fish = await (await request.post('/api/projects', { data: { type: 'collection', name: 'Fish', parents: [pond.key] } })).json();
	await request.post('/api/projects', { data: { type: 'collection', name: 'Trout', parents: [fish.key] } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();

	// Outside a project, the projects are the folders; opening one shows its collections.
	const folders = (name: string) => page.getByRole('listbox', { name });
	await folders('Projects').getByRole('option', { name: /Pond/ }).dblclick();
	await folders('Collections').getByRole('option', { name: /Fish/ }).dblclick();
	await expect(folders('Collections').getByRole('option', { name: /Trout/ })).toBeVisible();
});

test('the Runs panel’s top edge is dragged taller, and it keeps the height (E99)', async ({ page, request }) => {
	const made = await (await request.post('/api/automations', { data: { name: 'Sized', enabled: true, triggers: [{ kind: 'startup' }] } })).json();
	expect(made.id).toBeTruthy();
	await automationsEditor(page);
	await page.getByRole('row', { name: /Sized/ }).click();
	const runs = page.locator('.ae-history');
	const edge = page.getByRole('separator', { name: 'Height of the runs' });
	await expect(edge).toBeVisible();
	const before = (await runs.boundingBox())!.height;
	const at = (await edge.boundingBox())!;
	await page.mouse.move(at.x + at.width / 2, at.y + 3);
	await page.mouse.down();
	await page.mouse.move(at.x + at.width / 2, at.y - 120, { steps: 6 });
	await page.mouse.up();
	await expect.poll(async () => (await runs.boundingBox())!.height).toBeGreaterThan(before + 80);
});

/* Saved workspaces from the window (docs/editors/window/workspaces.md#saved-workspaces, F53b,
   F53c): Save Workspace… on a tab, Update Saved Workspace, + listing them by catalogue, and the
   Resource Manager listing, marking and dragging one onto the tabs; renaming and deleting one from
   + and the Resource Manager, each undone; and Generate Preview drawing one. */

import { expect, menu, openLayout, test, undoable } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

interface Saved { id: string; key: string; name: string; default?: boolean; root?: unknown; canvas?: unknown; asset: unknown }

const tabs = (page: Page) => page.getByRole('tablist', { name: 'Workspaces' }).getByRole('tab');

/** The engine's saved workspace of that name, if there is one. */
async function saved(request: APIRequestContext, name: string): Promise<Saved | undefined> {
	const { workspaces } = (await (await request.get('/api/workspaces')).json()) as { workspaces: Saved[] };
	return workspaces.find((w) => !w.default && w.name === name);
}

async function tabMenu(page: Page, tab: string, item: string): Promise<void> {
	await tabs(page).filter({ hasText: tab }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: item }).click();
}

test('a workspace is saved, updated, offered by + by catalogue and listed in the Resource Manager', async ({ page, request }) => {
	await openLayout(page);

	// Save Workspace… asks for a name. A startup workspace is its shipped saved one's, so Update is
	// offered already.
	await tabs(page).filter({ hasText: 'Layout' }).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Update Saved Workspace' })).toHaveCount(1);
	await page.getByRole('menuitem', { name: 'Save Workspace…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Save Workspace' });
	await dialog.getByRole('textbox', { name: 'Name' }).fill('Saved Layout');
	await dialog.getByRole('button', { name: 'Save' }).click();
	await expect(dialog).toHaveCount(0);
	await expect.poll(async () => !!(await saved(request, 'Saved Layout'))?.root).toBe(true);
	const ws = (await saved(request, 'Saved Layout'))!;

	// Filed in a catalogue, it's under it in Add Workspace's Workspace tab, before the shipped ones
	// the suite's defaults leave unfiled.
	const cat = (await (await request.post('/api/catalogues', { data: { path: 'Mine' } })).json()).catalogue;
	expect((await request.patch(`/api/workspaces/${ws.id}`, { data: { catalogue: cat.id } })).ok()).toBe(true);
	const plus = page.getByRole('button', { name: 'Add workspace' });
	const add = page.getByRole('menu', { name: 'Add Workspace' });
	await plus.click();
	await add.getByRole('tab', { name: 'Workspace', exact: true }).hover();
	await expect(add.locator('.mega-heading')).toHaveText(['Mine', 'Unassigned']);
	await expect(add.getByRole('group', { name: 'Mine' }).getByRole('menuitem', { name: 'Saved Layout' })).toBeVisible();
	await page.keyboard.press('Escape');

	// Made a canvas and updated, it's a canvas, under Canvas after New Canvas.
	await tabMenu(page, 'Layout', 'Convert to Canvas');
	await tabMenu(page, 'Layout', 'Update Saved Workspace');
	await expect.poll(async () => !!(await saved(request, 'Saved Layout'))?.canvas).toBe(true);
	await plus.click();
	await add.getByRole('tab', { name: 'Canvas', exact: true }).hover();
	await expect(add.locator('.mega-item')).toHaveText(['New Canvas', 'Saved Layout']);
	await expect(add.getByRole('group', { name: 'Mine' })).toBeVisible();
	await add.getByRole('tab', { name: 'Editor', exact: true }).hover();
	await add.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();

	// The Resource Manager lists it; Mark as Asset works on it, and dragged onto the tabs it's
	// added as one.
	const grid = page.getByRole('listbox', { name: 'Resources' });
	const card = grid.getByRole('option').filter({ hasText: 'Saved Layout' });
	await expect(card).toBeVisible();
	await card.click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Mark as Asset/ }).click();
	await expect.poll(async () => !!(await saved(request, 'Saved Layout'))?.asset).toBe(true);
	const before = await tabs(page).count();
	await card.dragTo(page.getByRole('tablist', { name: 'Workspaces' }));
	await expect(tabs(page)).toHaveCount(before + 1);
	await expect(tabs(page).last()).toHaveText('Saved Layout');
	await expect(page.getByRole('application', { name: 'Canvas' })).toBeVisible();
});

/** Save the Layout tab as a saved workspace of that name, through its dialog. */
async function saveLayout(page: Page, request: APIRequestContext, name: string): Promise<Saved> {
	await tabMenu(page, 'Layout', 'Save Workspace…');
	const dialog = page.getByRole('dialog', { name: 'Save Workspace' });
	await dialog.getByRole('textbox', { name: 'Name' }).fill(name);
	await dialog.getByRole('button', { name: 'Save' }).click();
	await expect.poll(async () => !!(await saved(request, name))).toBe(true);
	return (await saved(request, name))!;
}

/** Undo the last step, by its name in Edit › Undo. */
async function undo(page: Page, step: string): Promise<void> {
	await undoable(page, step);
	await menu(page, 'Edit', new RegExp(`^Undo ${step}\\b`));
}

test('a saved workspace is renamed and deleted from + and the Resource Manager, each undone', async ({ page, request }) => {
	await openLayout(page);
	await saveLayout(page, request, 'Saved Layout');
	const plus = page.getByRole('button', { name: 'Add workspace' });
	const add = page.getByRole('menu', { name: 'Add Workspace' });
	const row = async () => {
		await plus.click();
		await add.getByRole('tab', { name: 'Workspace', exact: true }).hover();
		await add.getByRole('menuitem', { name: 'Saved Layout' }).click({ button: 'right' });
	};

	// + : right-clicking it renames it, in a dialog, and Undo gives its name back.
	await row();
	await page.getByRole('menuitem', { name: 'Rename…' }).click();
	const rename = page.getByRole('dialog', { name: 'Rename Saved Workspace' });
	await rename.getByRole('textbox', { name: 'Name' }).fill('Renamed Layout');
	await rename.getByRole('button', { name: 'Rename' }).click();
	await expect.poll(async () => !!(await saved(request, 'Renamed Layout'))).toBe(true);
	await undo(page, 'Rename Saved Workspace');
	await expect.poll(async () => !!(await saved(request, 'Saved Layout'))).toBe(true);

	// Deleted from +, the tab saved as it stops offering Update; Undo brings it back, Update too.
	await row();
	await page.getByRole('menuitem', { name: 'Delete Saved Workspace' }).click();
	await expect.poll(async () => await saved(request, 'Saved Layout')).toBeUndefined();
	await page.keyboard.press('Escape');
	await tabs(page).filter({ hasText: 'Layout' }).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Update Saved Workspace' })).toHaveCount(0);
	await page.keyboard.press('Escape');
	await undo(page, 'Delete Saved Workspace');
	await expect.poll(async () => !!(await saved(request, 'Saved Layout'))).toBe(true);
	await tabs(page).filter({ hasText: 'Layout' }).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Update Saved Workspace' })).toBeVisible();
	await page.keyboard.press('Escape');

	// The Resource Manager: its sidebar renames it, its right-click deletes it, each undone.
	await plus.click();
	await add.getByRole('tab', { name: 'Editor', exact: true }).hover();
	await add.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const grid = page.getByRole('listbox', { name: 'Resources' });
	await grid.getByRole('option').filter({ hasText: 'Saved Layout' }).click();
	const name = page.getByRole('complementary', { name: 'Resource' }).getByRole('textbox', { name: 'Name' });
	await name.fill('Sidebar Name');
	await name.press('Enter');
	await expect.poll(async () => !!(await saved(request, 'Sidebar Name'))).toBe(true);
	await undo(page, 'Rename Saved Workspace');
	await expect.poll(async () => !!(await saved(request, 'Saved Layout'))).toBe(true);
	const card = grid.getByRole('option').filter({ hasText: /Saved Layout/ });
	await card.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Saved Workspace' }).click();
	await page.getByRole('dialog', { name: 'Delete the saved workspace “Saved Layout”?' }).getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(async () => await saved(request, 'Saved Layout')).toBeUndefined();
	await undo(page, 'Delete Saved Workspace');
	await expect.poll(async () => !!(await saved(request, 'Saved Layout'))).toBe(true);
});

test('Generate Preview draws a saved workspace’s areas as its asset’s picture', async ({ page, request }) => {
	await openLayout(page);
	const ws = await saveLayout(page, request, 'Saved Layout');
	expect((await request.patch(`/api/workspaces/${ws.id}`, { data: { asset: true } })).ok()).toBe(true);
	await page.getByRole('button', { name: 'Add workspace' }).click();
	const add = page.getByRole('menu', { name: 'Add Workspace' });
	await add.getByRole('tab', { name: 'Editor', exact: true }).hover();
	await add.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Saved Layout' }).click();

	const preview = page.getByRole('complementary', { name: 'Resource' }).getByRole('group', { name: 'Preview' });
	const picture = preview.getByRole('img', { name: 'Preview' });
	await expect(picture).toHaveCount(0);
	await preview.getByRole('button', { name: /^Generate Preview: draw its areas/ }).click();
	await expect(picture).toHaveAttribute('src', /^\/api\/previews\/preview-[0-9a-f]+\.webp$/);
	await expect.poll(async () => ((await saved(request, 'Saved Layout'))?.asset as { preview?: string } | null)?.preview ?? '').toMatch(/^preview-/);
	await undo(page, 'Change Asset');
	await expect(picture).toHaveCount(0);
});

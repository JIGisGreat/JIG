/* Editors' view options (docs/editors/window/toolbar-and-sidebar.md#view-options): each kind's in
   Preferences, an area's own over them. */

import { expect, openLayout, overCanvas, test, putLayout } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const header = (page: Page) => page.getByRole('toolbar', { name: 'Node Editor header' }).first();
const nodeArea = (page: Page) => page.locator('.area').filter({ has: header(page) }).first();
const grid = (page: Page) => nodeArea(page).locator('.svelte-flow__background');

const savedLayout = async (request: APIRequestContext) => (await request.get('/api/layout')).json();

interface Leaf { kind: 'area'; type: string; spaces: Record<string, Record<string, unknown>>; settings?: Record<string, Record<string, unknown>> }
type Tree = Leaf | { kind: 'split'; a: Tree; b: Tree };

/** The first area showing a node editor in the saved layout's workspace named `name`. */
function nodeLeaf(layout: { workspaces: { name: string; root: Tree }[] }, name = 'Layout'): Leaf {
	const stack = [layout.workspaces.find((w) => w.name === name)!.root];
	while (stack.length) {
		const t = stack.pop()!;
		if (t.kind === 'area') { if (t.type === 'node') return t; }
		else stack.push(t.b, t.a);
	}
	throw new Error('no node editor area');
}

test('a kind’s view options are set in Preferences, and an area sets its own (244b)', async ({ page, request }) => {
	await openLayout(page);
	await expect(grid(page)).toHaveCount(1);

	// Preferences › Interface › View: no grid in any Node Editor.
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Editors', exact: true }).click();
	const switch_ = prefs.getByRole('checkbox', { name: 'Grid', exact: true });
	await prefs.getByText('Grid', { exact: true }).click();
	await expect(switch_).not.toBeChecked();
	await expect.poll(async () => (await savedLayout(request)).interface?.editor_view).toEqual({ node: { grid: false } });
	await page.keyboard.press('Escape');
	await expect(grid(page)).toHaveCount(0);

	// This area's Editor Settings › View says what it follows, and sets its own.
	await overCanvas(page);
	await page.keyboard.press('n');
	const sidebar = nodeArea(page).getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	const field = sidebar.getByRole('combobox', { name: /^Grid/ });
	await expect(field).toContainText('Preferences (Off)');
	await field.click();
	await page.getByRole('option', { name: 'On', exact: true }).click();
	await expect(grid(page)).toHaveCount(1);

	// The header's View menu sets the area's own too.
	await header(page).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Grid', exact: true }).click();
	await expect(grid(page)).toHaveCount(0);
	await expect(field).toContainText('Off');
	await expect.poll(async () => nodeLeaf(await savedLayout(request)).settings?.node?.view).toEqual({ grid: false });
});

test('snapping to the grid follows Preferences until the area sets its own', async ({ page, request }) => {
	await openLayout(page);
	const magnet = header(page).getByRole('button', { name: 'Snap to grid' });
	await expect(magnet).toHaveClass(/ghost/);

	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Editors', exact: true }).click();
	await prefs.getByText('Snap to Grid', { exact: true }).click();
	await expect.poll(async () => (await savedLayout(request)).interface?.editor_view).toEqual({ node: { snap: true } });
	await page.keyboard.press('Escape');
	await expect(magnet).toHaveClass(/solid/);

	// Shift+Tab sets the area's own.
	await overCanvas(page);
	await page.keyboard.press('Shift+Tab');
	await expect(magnet).toHaveClass(/ghost/);
	await expect.poll(async () => nodeLeaf(await savedLayout(request)).settings?.node?.view).toEqual({ snap: false });
});

test('an older layout’s view options become the area’s own (244b)', async ({ page, request }) => {
	await openLayout(page);
	// As saved before view options followed Preferences: in the area's state.
	await expect.poll(async () => !!(await savedLayout(request)).workspaces && !!nodeLeaf(await savedLayout(request)).spaces.node).toBe(true);
	const layout = await savedLayout(request);
	nodeLeaf(layout).spaces.node.grid = false;
	await putLayout(page, request, layout);

	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(header(page)).toBeVisible();
	await expect(grid(page)).toHaveCount(0);
	await expect.poll(async () => {
		const leaf = nodeLeaf(await savedLayout(request));
		return [leaf.spaces.node.grid, leaf.settings?.node?.view];
	}).toEqual([undefined, { grid: false }]);
});

test('a long list in Preferences has a search field, and Enter picks the first match', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Editors', exact: true }).click();
	await prefs.getByRole('combobox', { name: 'Editor', exact: true }).click();
	await expect(page.getByRole('textbox', { name: 'Search Editor' })).toBeFocused();
	await page.keyboard.type('text');
	await expect(page.getByRole('option')).toHaveText(['Text Editor']);
	await page.keyboard.press('Enter');
	await expect(prefs.getByText('Text Editor View', { exact: true })).toBeVisible();
});

test('a field’s tooltip isn’t clipped by the Preferences page around it', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Editors', exact: true }).click();
	const info = prefs.locator('.tooltip-icon').first();
	await info.scrollIntoViewIfNeeded();
	await info.hover();
	const tip = page.getByRole('tooltip');
	await expect(tip).toBeVisible();
	// The window's one bubble, outside the page, and inside the window.
	expect(await tip.evaluate((el) => !el.closest('[role="dialog"]'))).toBe(true);
	const box = (await tip.boundingBox())!;
	const view = page.viewportSize()!;
	expect(box.x).toBeGreaterThanOrEqual(0);
	expect(box.x + box.width).toBeLessThanOrEqual(view.width);
});

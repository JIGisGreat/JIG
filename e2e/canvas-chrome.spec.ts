/* A canvas's own chrome (docs/editors/window/canvases.md#the-canvass-header): a header with View,
   Select and Add, as the Node Editor's, and the editors' background with the dots as View › Grid.
   */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';
import type { Locator, Page } from '@playwright/test';

// A 1×1 PNG.
const PNG = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
	'base64'
);

const theWindow = (page: Page) => page.locator('[data-canvas-window]');
const header = (page: Page) => page.getByRole('toolbar', { name: 'Canvas header' });
const thePlane = (page: Page) => page.getByRole('application', { name: 'Canvas' });
// The canvas's own, named apart from a window's editors' "Toolbar" and "Sidebar".
const canvasToolbar = (page: Page) => page.getByRole('complementary', { name: 'Canvas toolbar' });
const canvasSidebar = (page: Page) => page.getByRole('complementary', { name: 'Canvas sidebar' });
/** View › Grid's dots, which have no role: decoration behind the plane. */
const dots = (page: Page) => thePlane(page).locator('.pb-grid');

async function convert(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect(theWindow(page)).toHaveCount(1);
}

async function pick(page: Page, menu: string, item: RegExp | string): Promise<void> {
	await header(page).getByRole('button', { name: menu, exact: true }).click();
	await page.getByRole('menuitem', { name: item }).click();
}

const background = (at: Locator) => at.first().evaluate((el) => getComputedStyle(el).backgroundColor);

test('a canvas has a header of its own and the editors’ background, its dots a view option (7487, ea6f)', async ({ page, request }) => {
	await convert(page);
	await expect(header(page)).toBeVisible();
	// An open header menu's button closes it again, here as in every editor.
	const view = header(page).getByRole('button', { name: 'View', exact: true });
	await view.click();
	await expect(page.getByRole('menu')).toHaveCount(1);
	await view.click();
	await expect(page.getByRole('menu')).toHaveCount(0);
	// A canvas is a workspace's kind, not an editor type: no menu to change it.
	await expect(header(page).getByRole('button', { name: /^Editor type/ })).toHaveCount(0);
	// The window, below the header and its title bar, still fits the view whole.
	const win = (await theWindow(page).boundingBox())!;
	const plane = (await thePlane(page).boundingBox())!;
	expect(win.y + win.height).toBeLessThanOrEqual(plane.y + plane.height + 1);
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/canvas-header.png` });

	// The plane is the colour every editor is, with the dots over it until View › Grid is off.
	expect(await background(thePlane(page))).toBe(await background(theWindow(page).locator('[data-area]')));
	await expect(dots(page)).toHaveCount(1);
	await pick(page, 'View', /^Grid/);
	await expect(dots(page)).toHaveCount(0);
	await expect.poll(async () => {
		const ws = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		return ws?.canvas?.area?.settings?.canvas?.view?.grid;
	}).toBe(false);

	// Add puts a note in the middle of the view; Select takes every window and note.
	await header(page).getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Note/ }).click();
	await expect(page.locator('[data-canvas-note]')).toHaveCount(1);
	await page.keyboard.press('Escape');
	await pick(page, 'Select', /^All/);
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(1);
	await pick(page, 'Select', /^Invert/);
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(0);

	// As the Node Editor's keys over the empty plane, once View › Zoom Out leaves some: A for all,
	// Alt+A for none.
	await pick(page, 'View', /^Zoom Out/);
	await pick(page, 'View', /^Zoom Out/);
	const empty = { x: plane.x + 10, y: plane.y + plane.height - 10 };
	await page.mouse.move(empty.x, empty.y);
	await page.keyboard.press('a');
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(1);
	await page.keyboard.press('Alt+a');
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(0);
	// Ctrl+I inverts it.
	await page.keyboard.press('Control+i');
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(1);
	await page.keyboard.press('Control+i');
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(0);
	// The status bar gives the canvas's hints.
	await expect(page.getByText('Note / text')).toBeVisible();
	// The empty plane's right-click offers Select too.
	await page.mouse.click(empty.x, empty.y, { button: 'right' });
	await page.getByRole('menuitem', { name: /^Select/ }).hover();
	await page.getByRole('menuitem', { name: /^All/ }).click();
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(1);

	// Right-clicking the header gives its options: flipped to the bottom, it stays there.
	await header(page).click({ button: 'right', position: { x: plane.width / 2, y: 10 } });
	await page.getByRole('menuitem', { name: 'Flip to Bottom' }).click();
	const flipped = (await header(page).boundingBox())!;
	expect(flipped.y).toBeGreaterThan(plane.y + plane.height / 2);
});

test('a canvas has the toolbar and sidebar an editor has: tools, Add, Editor Settings (ed48, 14a0)', async ({ page }) => {
	await convert(page);
	// The canvas's own, not its window's Node Editor's.
	const toolbar = canvasToolbar(page);
	// Open at first, the annotate tools at its top, beside the plane rather than over a window.
	await expect(toolbar).toBeVisible();
	await expect(toolbar.getByRole('toolbar', { name: 'Annotate' })).toBeVisible();
	const tb = (await toolbar.boundingBox())!;
	const plane = (await thePlane(page).boundingBox())!;
	expect(plane.x).toBeGreaterThanOrEqual(tb.x + tb.width - 1);
	// The window Convert to Canvas made fits the plane the toolbar leaves, with a margin.
	const win = (await theWindow(page).boundingBox())!;
	expect(Math.abs(win.width - (plane.width - 200))).toBeLessThan(8);

	// What Add offers, a click away: a note in the middle of the view.
	await toolbar.getByRole('button', { name: 'Note', exact: true }).click();
	await expect(page.locator('[data-canvas-note]')).toHaveCount(1);
	await page.keyboard.press('Escape');

	// The header's button opens the sidebar: its frames (30f2), and Editor Settings with the
	// canvas's view and background.
	await header(page).getByRole('button', { name: 'Sidebar', exact: true }).click();
	const sidebar = canvasSidebar(page);
	await expect(sidebar.getByText('No frames.', { exact: false })).toBeVisible();
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	await expect(sidebar.getByText('Background', { exact: true })).toBeVisible();
	await expect(sidebar.getByText('Grid', { exact: true })).toBeVisible();
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/canvas-regions.png` });

	// View hides the toolbar; the plane takes its room.
	await pick(page, 'View', /^Toolbar/);
	await expect(toolbar).toHaveCount(0);
	expect((await thePlane(page).boundingBox())!.x).toBeLessThan(plane.x);
});

test('Overlap runs the plane under the toolbar and sidebar, the zoom buttons and minimap clear of them (ed48, 600d)', async ({ page }) => {
	await convert(page);
	const toolbar = canvasToolbar(page);
	const sidebar = canvasSidebar(page);
	await header(page).getByRole('button', { name: 'Sidebar', exact: true }).click();
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	await pick(page, 'View', /^Minimap/);
	const before = (await thePlane(page).boundingBox())!;

	await sidebar.getByRole('combobox', { name: /^Overlap/ }).click();
	await page.getByRole('option', { name: 'On', exact: true }).click();
	await expect.poll(async () => (await thePlane(page).boundingBox())!.x).toBeLessThan(before.x - 50);
	const tb = (await toolbar.boundingBox())!;
	const sb = (await sidebar.boundingBox())!;
	expect((await page.getByRole('toolbar', { name: 'Canvas view controls' }).boundingBox())!.x).toBeGreaterThanOrEqual(tb.x + tb.width - 1);
	const map = (await page.getByRole('img', { name: 'Minimap' }).boundingBox())!;
	expect(map.x + map.width).toBeLessThanOrEqual(sb.x + 1);

	// Swapped from the header's right-click, the toolbar is on the right.
	await header(page).click({ button: 'right', position: { x: before.width / 2, y: 10 } });
	await page.getByRole('menuitem', { name: /Swap Toolbar and Sidebar/ }).click();
	await expect.poll(async () => (await toolbar.boundingBox())!.x).toBeGreaterThan((await sidebar.boundingBox())!.x);
});

test('T and N show the regions, X deletes after the search had focus, and Ctrl pans over a window (8e46, 181c, aa53)', async ({ page, request }) => {
	await convert(page);
	const toolbar = canvasToolbar(page);
	const sidebar = canvasSidebar(page);
	// Over the header, as over the plane, T and N are the toolbar and sidebar.
	const head = (await header(page).boundingBox())!;
	await page.mouse.move(head.x + head.width / 2, head.y + head.height / 2);
	await page.keyboard.press('t');
	await expect(toolbar).toHaveCount(0);
	await page.keyboard.press('n');
	await expect(sidebar).toBeVisible();
	await page.keyboard.press('n');
	await expect(sidebar).toHaveCount(0);
	await page.keyboard.press('t');
	await expect(toolbar).toBeVisible();

	// Zoomed out, a note added with Shift+N over the empty plane.
	await pick(page, 'View', /^Zoom Out/);
	await pick(page, 'View', /^Zoom Out/);
	const plane = (await thePlane(page).boundingBox())!;
	const empty = { x: plane.x + plane.width - 60, y: plane.y + plane.height - 60 };
	await page.mouse.move(empty.x, empty.y);
	await page.keyboard.press('Shift+N');
	await page.keyboard.type('Gone soon');
	await page.keyboard.press('Escape');
	await expect(page.locator('[data-canvas-note]')).toHaveCount(1);

	// The toolbar's search had the focus; a click on the note selects it and ends that, so X deletes.
	const search = toolbar.getByRole('searchbox', { name: 'Search' });
	await search.click();
	await expect(search).toBeFocused();
	await page.locator('[data-canvas-note]').click();
	await expect(search).not.toBeFocused();
	await page.mouse.move(empty.x, empty.y);
	await page.keyboard.press('x');
	await expect(page.locator('[data-canvas-note]')).toHaveCount(0);
	await expect(search).toHaveValue('');

	// Ctrl and a middle drag over the window pan the plane; without Ctrl it's the window's.
	const view = async () => (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas?.view;
	const win = (await theWindow(page).boundingBox())!;
	const mid = { x: win.x + win.width / 2, y: win.y + win.height / 2 };
	await expect.poll(async () => (await view())?.x).toBeDefined();
	const before = await view();
	await page.mouse.move(mid.x, mid.y);
	await page.keyboard.down('Control');
	await page.mouse.down({ button: 'middle' });
	await page.mouse.move(mid.x + 80, mid.y + 40, { steps: 5 });
	await page.mouse.up({ button: 'middle' });
	await page.keyboard.up('Control');
	await expect.poll(async () => (await theWindow(page).boundingBox())!.x).toBeGreaterThan(win.x + 70);
	await expect.poll(async () => (await view())?.x).not.toBe(before.x);
});

test('a canvas’s toolbar finds an entry by other words and drags it onto the plane (E75)', async ({ page }) => {
	await convert(page);
	const toolbar = canvasToolbar(page);
	// Its keywords, as the Node Editor's toolbar searches a node's.
	await toolbar.getByRole('searchbox').fill('picture');
	await expect(toolbar.getByRole('button', { name: 'Image…', exact: true })).toBeVisible();
	await expect(toolbar.getByRole('button', { name: 'Note', exact: true })).toHaveCount(0);
	await toolbar.getByRole('searchbox').fill('');

	// Dragged onto the empty plane left of the window, a note is added where it's let go.
	const plane = (await thePlane(page).boundingBox())!;
	const win = (await theWindow(page).boundingBox())!;
	const at = { x: (win.x - plane.x) / 2, y: plane.height / 2 };
	await toolbar.getByRole('button', { name: 'Note', exact: true }).dragTo(thePlane(page), { targetPosition: at });
	const note = page.locator('[data-canvas-note]');
	await expect(note).toHaveCount(1);
	const box = (await note.boundingBox())!;
	expect(box.x + box.width / 2).toBeLessThan(win.x);
	expect(Math.abs(box.y + box.height / 2 - (plane.y + at.y))).toBeLessThan(box.height);
});

test('a canvas’s Editor Settings put a picture behind the plane, the windows’ editors keeping theirs (H51)', async ({ page, request }) => {
	const health = await (await request.get('/api/health')).json();
	mkdirSync(health.paths.files, { recursive: true });
	writeFileSync(join(health.paths.files, 'sky.png'), PNG);
	await convert(page);
	await header(page).getByRole('button', { name: 'Sidebar', exact: true }).click();
	await canvasSidebar(page).getByRole('tab', { name: 'Editor Settings' }).click();
	await canvasSidebar(page).getByRole('button', { name: 'Choose', exact: true }).click();
	await page.getByRole('textbox', { name: 'File' }).fill('sky.png');
	await page.getByRole('dialog').getByRole('button', { name: 'Use Picture', exact: true }).click();

	// The backdrop has no role, as it's decoration: it's found by its class.
	await expect(thePlane(page).locator('.bd-picture')).toHaveCount(1);
	await expect(thePlane(page).locator('.bd-picture')).toHaveAttribute('style', /\/api\/backgrounds\/background-/);
	await expect(theWindow(page).locator('.bd-picture')).toHaveCount(0);
	// The canvas's area's own, kept with the layout.
	await expect.poll(async () => {
		const ws = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		return JSON.stringify(ws?.canvas?.area?.settings ?? {});
	}).toContain('"picture":"background-');
});

test('Preferences lists Canvas among the editors, with its view options (H51)', async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Editors', exact: true }).click();
	await prefs.getByRole('combobox', { name: 'Editor', exact: true }).click();
	await page.getByRole('option', { name: 'Canvas', exact: true }).click();
	await expect(prefs.getByText('Canvas View', { exact: true })).toBeVisible();
	await expect(prefs.getByRole('checkbox', { name: 'Grid', exact: true })).toBeChecked();
	const minimap = prefs.getByRole('checkbox', { name: 'Minimap', exact: true });
	await expect(minimap).not.toBeChecked();
	await prefs.getByText('Minimap', { exact: true }).click();
	await expect(minimap).toBeChecked();
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).interface?.editor_view).toEqual({ canvas: { minimap: true } });
	await page.keyboard.press('Escape');

	// Every canvas has the minimap now, its area setting nothing of its own.
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect(page.getByRole('img', { name: 'Minimap' })).toBeVisible();
});

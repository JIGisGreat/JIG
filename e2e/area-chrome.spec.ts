/* Every area's header, toolbar and sidebar (docs/editors/window/area-header.md,
   #toolbar-and-sidebar, #overlap-and-sides). */

import { expect, openLayout, overCanvas, test } from './fixtures.ts';
import type { APIRequestContext, Locator, Page } from '@playwright/test';

// Wide enough that one split leaves areas wider than the narrow limit, and two don't.
test.use({ viewport: { width: 1600, height: 900 } });

const header = (page: Page) => page.getByRole('toolbar', { name: 'Node Editor header' }).first();

/** The node editor's area, by its header. */
const nodeArea = (page: Page) => page.locator('.area').filter({ has: header(page) }).first();

const savedInterface = async (request: APIRequestContext) => (await (await request.get('/api/layout')).json()).interface;

test('the workflow selector, with what acts on it, is centred on the whole header (8089, S14)', async ({ page }) => {
	await openLayout(page);
	// The middle holds the browser, the name, Save and Close, and nothing else.
	const middle = header(page).locator('.ah-centre');
	await expect(middle.getByRole('button', { name: 'Browse workflows' })).toBeVisible();
	const name = middle.getByRole('textbox', { name: 'Workflow name' });
	await expect(name).toBeVisible();
	await expect(middle.getByRole('button', { name: 'Close workflow' })).toBeVisible();
	const bar = (await header(page).boundingBox())!;
	const box = (await middle.boundingBox())!;
	expect(Math.abs(box.x + box.width / 2 - (bar.x + bar.width / 2))).toBeLessThan(1);
	// Save is next to the name.
	const save = (await middle.getByRole('button', { name: 'Save', exact: true }).boundingBox())!;
	expect(save.x).toBeGreaterThan((await name.boundingBox())!.x);
});

test('every editor that shows one thing has the same selector (S14)', async ({ page }) => {
	await openLayout(page);
	const types = ['Text Editor', 'Terminal', 'Layout Editor', 'Widget', 'Dashboard', 'Chat', 'Prompts', 'Skills', 'Agents'];
	for (const type of types) {
		await page.getByRole('toolbar', { name: /header$/ }).first().getByRole('button', { name: /^Editor type:/ }).click();
		await page.getByRole('menuitem', { name: type, exact: true }).click();
		const middle = page.getByRole('toolbar', { name: `${type} header` }).locator('.ah-centre');
		await expect(middle.getByRole('button', { name: /^Browse / }), type).toBeVisible();
	}
});

test('the toolbar and sidebar overlap the body and swap sides (cf3a b7e1)', async ({ page, request }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('n');
	const area = nodeArea(page);
	const toolbar = area.getByRole('complementary', { name: 'Toolbar' });
	const sidebar = area.getByRole('complementary', { name: 'Sidebar' });
	const canvas = area.locator('.svelte-flow');

	// Pushed aside: the canvas starts after the toolbar.
	const before = (await canvas.boundingBox())!;
	expect(before.x).toBeGreaterThan((await toolbar.boundingBox())!.x + 100);

	// This area's Editor Settings: Overlap On. The canvas runs under both.
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	await sidebar.getByRole('combobox', { name: /^Overlap/ }).click();
	await page.getByRole('option', { name: 'On', exact: true }).click();
	await expect.poll(async () => (await canvas.boundingBox())!.x).toBeLessThan((await toolbar.boundingBox())!.x + 10);
	await expect.poll(async () => (await canvas.boundingBox())!.width).toBeGreaterThan(before.width + 100);

	// Swap from the area menu: the toolbar goes right, the sidebar left.
	await header(page).click({ button: 'right', position: { x: 300, y: 10 } });
	await page.getByRole('menuitem', { name: /Swap Toolbar and Sidebar/ }).click();
	await expect.poll(async () => (await toolbar.boundingBox())!.x).toBeGreaterThan((await sidebar.boundingBox())!.x);

	// Preferences › Interface: every editor's, a level under the area's.
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Editors', exact: true }).click();
	await prefs.getByText('Swap Sides', { exact: true }).click();
	await expect.poll(async () => (await savedInterface(request)).regions).toEqual({ overlap: false, swapped: true, opacity: 72, blur: 8 });
	// With Overlap on, the overlapping regions' Opacity and Blur, for every editor (7072).
	await prefs.getByText('Overlap', { exact: true }).first().click();
	await setNumber(page, prefs, 'Opacity (%)', '50');
	await expect.poll(async () => (await savedInterface(request)).regions).toEqual({ overlap: true, swapped: true, opacity: 50, blur: 8 });
	await expect.poll(() => sidebar.evaluate((el) => getComputedStyle(el).getPropertyValue('--region-opacity'))).toBe('50%');
	await page.keyboard.press('Escape');

	// And the area's own over it, in its Editor Settings.
	await setNumber(page, sidebar, 'Opacity (%)', '30');
	await expect.poll(() => sidebar.evaluate((el) => getComputedStyle(el).getPropertyValue('--region-opacity'))).toBe('30%');
	await sidebar.getByRole('button', { name: /^Back to Preferences \(50\)/ }).click();
	await expect.poll(() => sidebar.evaluate((el) => getComputedStyle(el).getPropertyValue('--region-opacity'))).toBe('50%');
});

/** Type a number into the first such `NumberField`: Enter on its slider makes it a text field. */
async function setNumber(page: Page, within: Locator, name: string, value: string) {
	await within.getByRole('slider', { name }).first().focus();
	await page.keyboard.press('Enter');
	await within.getByRole('textbox', { name }).first().fill(value);
	await page.keyboard.press('Enter');
}

test('elsewhere Overlap only makes them see-through (cf3a)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Editors', exact: true }).click();
	await prefs.getByText('Overlap', { exact: true }).first().click();
	await page.keyboard.press('Escape');

	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const catalogues = page.getByRole('complementary', { name: 'Catalogues' });
	await expect(catalogues).toBeVisible();
	// See-through, and the body after it rather than under it.
	expect(await catalogues.evaluate((el) => getComputedStyle(el).backdropFilter)).toContain('blur');
	const edge = (await catalogues.boundingBox())!;
	const body = (await catalogues.locator('xpath=following-sibling::*[1]').boundingBox())!;
	expect(body.x).toBeGreaterThanOrEqual(edge.x + edge.width - 1);
});

test('a toolbar is hidden while its area is too small for it, and comes back (a7e6)', async ({ page }) => {
	await openLayout(page);
	const toolbars = page.getByRole('complementary', { name: 'Toolbar' });
	await expect(toolbars).toHaveCount(1);

	// Two areas of about 800 pixels: both keep it.
	await header(page).click({ button: 'right', position: { x: 300, y: 10 } });
	await page.getByRole('menuitem', { name: 'Vertical Split' }).click();
	await expect(toolbars).toHaveCount(2);

	// One of them split again, about 400 each: too small for theirs, which are hidden but open.
	await header(page).click({ button: 'right', position: { x: 200, y: 10 } });
	await page.getByRole('menuitem', { name: 'Vertical Split' }).click();
	await expect(toolbars).toHaveCount(1);

	// A wider window has room for all three again.
	await page.setViewportSize({ width: 3200, height: 900 });
	await expect(toolbars).toHaveCount(3);
});

test('the browser drops down centred under the selector, at least as wide (S14, E84)', async ({ page }) => {
	await openLayout(page);
	// A mega menu (E84): centred under the selector, at least as wide.
	const selector = header(page).getByRole('group', { name: 'Workflows' });
	await selector.getByRole('button', { name: 'Browse workflows' }).click();
	let menu = page.getByRole('menu', { name: 'Workflows' });
	let box = (await selector.boundingBox())!;
	let drop = (await menu.boundingBox())!;
	expect(drop.width).toBeGreaterThanOrEqual(box.width - 1);
	expect(Math.abs(drop.x + drop.width / 2 - (box.x + box.width / 2))).toBeLessThan(1);
	await page.keyboard.press('Escape');

	// The Text Editor's too (E84b), with nothing shown: one list of New Text and what's missing.
	await page.getByRole('toolbar', { name: /header$/ }).first().getByRole('button', { name: /^Editor type:/ }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	const narrow = page.getByRole('toolbar', { name: 'Text Editor header' }).getByRole('group', { name: 'Texts' });
	await narrow.getByRole('button', { name: 'Browse texts' }).click();
	menu = page.getByRole('menu', { name: 'Texts' });
	await expect(menu.getByRole('menuitem', { name: /^New Text/ })).toBeVisible();
	// Its keys, on a desktop, where a phone leaves them out (phone.spec.ts).
	await expect(menu.getByRole('menuitem', { name: /^New Text/ }).locator('.mega-hint')).toHaveText('Alt+N');
	await expect(menu.getByRole('menuitem', { name: 'No open texts' })).toBeDisabled();
	box = (await narrow.boundingBox())!;
	drop = (await menu.boundingBox())!;
	expect(drop.width).toBeGreaterThanOrEqual(box.width - 1);
	expect(Math.abs(drop.x + drop.width / 2 - (box.x + box.width / 2))).toBeLessThan(1);
});

test('a menu item’s keys show on a desktop, beside other items’ hints (F52 review)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: /^Undo/ }).locator('.pm-hint')).toHaveText('Ctrl+Z');
	await expect(page.getByRole('menuitem', { name: /^Redo/ }).locator('.pm-hint')).toHaveText('Ctrl+Shift+Z');
});

test('right-clicking a browser’s item offers Rename and what its list offers, never the browser’s menu (E16b)', async ({ page, request }) => {
	const names = async () => ((await (await request.get('/api/workflows')).json()) as { name: string }[]).map((w) => w.name);
	await openLayout(page);
	const selector = header(page).getByRole('group', { name: 'Workflows' });
	const browse = selector.getByRole('button', { name: 'Browse workflows' });

	// What can be made has no menu of its own.
	await browse.click();
	const workflows = page.getByRole('menu', { name: 'Workflows' });
	await workflows.getByRole('menuitem', { name: 'New Workflow' }).click({ button: 'right' });
	await expect(page.getByRole('menu', { name: 'New Workflow' })).toHaveCount(0);
	await expect(workflows).toBeVisible();

	// Rename shows it and selects its name to type over.
	await workflows.getByRole('menuitem', { name: 'Default Behaviour' }).last().click({ button: 'right' });
	const own = page.getByRole('menu', { name: 'Default Behaviour' });
	await expect(own.getByRole('menuitem', { name: 'Delete Workflow…' })).toBeVisible();
	await own.getByRole('menuitem', { name: 'Rename' }).click();
	await expect(workflows).toBeHidden();
	const field = selector.getByRole('textbox', { name: 'Workflow name' });
	await expect(field).toHaveValue('Default Behaviour');
	await expect(field).toBeFocused();
	await page.keyboard.type('Helper');
	await page.keyboard.press('Enter');
	await expect(field).toHaveValue('Helper');

	// Delete asks first, as everywhere else.
	await browse.click();
	await workflows.getByRole('menuitem', { name: 'Text Basics' }).last().click({ button: 'right' });
	await page.getByRole('menu', { name: 'Text Basics' }).getByRole('menuitem', { name: 'Delete Workflow…' }).click();
	await page.getByRole('dialog', { name: 'Delete the workflow “Text Basics”?' }).getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(names).not.toContain('Text Basics');
});

test('a header too narrow for what it holds keeps its buttons’ sizes and scrolls, by the wheel or a drag (E23)', async ({ page }) => {
	await page.setViewportSize({ width: 560, height: 600 });
	await openLayout(page);
	const bar = header(page);
	const sidebar = bar.getByRole('button', { name: 'Sidebar', exact: true });
	const size = async () => (await sidebar.boundingBox())!;
	expect(await bar.evaluate((e) => e.scrollWidth > e.clientWidth)).toBe(true);
	// Off the end, at its size, then scrolled into view by the wheel.
	await page.setViewportSize({ width: 1600, height: 600 });
	const wide = await size();
	await page.setViewportSize({ width: 560, height: 600 });
	await bar.hover({ position: { x: 100, y: 5 } });
	await page.mouse.wheel(0, 1000);
	await expect(sidebar).toBeInViewport();
	expect((await size()).width).toBeCloseTo(wide.width, 0);
	// Dragged back with the middle button.
	const start = await bar.evaluate((e) => e.scrollLeft);
	const at = (await bar.boundingBox())!;
	await page.mouse.move(at.x + 200, at.y + at.height / 2);
	await page.mouse.down({ button: 'middle' });
	await page.mouse.move(at.x + 400, at.y + at.height / 2);
	await page.mouse.up({ button: 'middle' });
	expect(await bar.evaluate((e) => e.scrollLeft)).toBeLessThan(start);
});

test('the thumbnails’ slider folds into a button when the header is too narrow for it (E24)', async ({ page }) => {
	await page.setViewportSize({ width: 560, height: 600 });
	await openLayout(page);
	await header(page).getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const bar = page.getByRole('toolbar', { name: 'Resource Manager header' });
	await bar.getByRole('button', { name: 'Thumbnail Size' }).click();
	const panel = page.getByRole('dialog', { name: 'Thumbnail Size' });
	await panel.getByRole('slider').fill('4');
	await expect(panel.getByText('256 px')).toBeVisible();
	await page.keyboard.press('Escape');
	// Wide enough again, the slider's back.
	await page.setViewportSize({ width: 1600, height: 600 });
	await expect(bar.getByRole('slider', { name: 'Thumbnail size' })).toHaveAttribute('aria-valuetext', '256 px');
	await expect(bar.getByRole('button', { name: 'Thumbnail Size' })).toBeHidden();
});

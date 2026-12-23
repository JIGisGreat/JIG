/* The Quick Menu (docs/editors/preferences/interface.md#pies): Alt+Q's pie in every editor,
   Global's defaults until an editor type has its own, a wedge running its command as the command
   palette does; the Node Editor's taking node types, placed where it opened, picked by a click, by
   its number pad key or by holding the key and letting go toward one; Add to and Remove from Quick
   Menu on menu items' right-click, greyed with a tooltip when it's full (F54a); and Preferences ›
   Interface › Pies setting a wedge from a search, and Edit › Command Palette… (F54b). */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, overCanvas, test, putLayout } from './fixtures.ts';

const pie = (page: Page) => page.getByRole('menu', { name: 'Quick Menu', exact: true });
const slices = (page: Page) => pie(page).getByRole('menuitem');
const nodes = (page: Page, name: string) => page.locator('.svelte-flow__node').filter({ hasText: name });
const wedges = async (request: APIRequestContext, scope: string) =>
	((await (await request.get('/api/layout')).json()).interface?.quick_menu?.[scope] ?? []).map((w: { id: string } | null) => w?.id ?? null);

/** Takes Command Palette… out of Global's defaults through its right-click, freeing the bottom. */
async function freeBottom(page: Page, request: APIRequestContext): Promise<void> {
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Command Palette… F3', exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Remove from Quick Menu', exact: true }).click();
	await expect.poll(async () => (await wedges(request, 'global'))[2]).toBeNull();
	await page.keyboard.press('Escape');
}

async function openPie(page: Page, x = 400, y = 250): Promise<void> {
	await overCanvas(page, x, y);
	await page.keyboard.press('Alt+q');
	await expect(pie(page)).toBeVisible();
}

test("Alt+Q over an Info editor opens Global's defaults, and a wedge runs its command", async ({ page }) => {
	await openLayout(page);
	const info = page.getByRole('toolbar', { name: 'Info header' });
	const box = (await info.boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height + 60);
	await page.keyboard.press('Alt+q');
	await expect(pie(page)).toBeVisible();
	await expect(slices(page)).toHaveCount(8);
	await expect(pie(page).locator('.pie-ghost')).toHaveCount(0);
	await expect(slices(page).nth(2)).toHaveAccessibleName('Command Palette…');
	await expect(slices(page).nth(4)).toHaveAccessibleName('Toggle Full Screen Area');
	await expect(pie(page).getByRole('menuitem', { name: 'Undo', exact: true })).toBeDisabled(); // nothing to undo
	await expect(pie(page).getByRole('menuitem', { name: 'Maximize Area' })).toHaveAttribute('aria-keyshortcuts', '8');
	await page.keyboard.press('8');
	await expect(pie(page)).toHaveCount(0);
	await expect(page.locator('[data-area]')).toHaveCount(1); // the Info editor, maximized
	await expect(info).toBeVisible();
	await page.getByRole('button', { name: 'Back to Previous' }).click();

	// Not while typing: the key is the field's.
	await page.getByRole('tab', { name: 'Layout' }).click();
	await page.getByRole('textbox', { name: 'Workflow name' }).focus();
	await page.keyboard.press('Alt+q');
	await expect(pie(page)).toHaveCount(0);
});

test("the Node Editor's pie places a node type added from a node's right-click, and takes it out again", async ({ page, request }) => {
	await openLayout(page);
	await freeBottom(page, request);
	const joins = await nodes(page, 'Join Strings').count();
	await nodes(page, 'Join Strings').first().click({ button: 'right', position: { x: 20, y: 10 } });
	await page.getByRole('menuitem', { name: 'Add to Quick Menu', exact: true }).click();
	// Started from Global's, into its empty bottom wedge.
	await expect.poll(async () => (await wedges(request, 'node'))[2]).toMatch(/^add:/);
	expect((await wedges(request, 'node'))[0]).toBe('top:edit/undo');

	await openPie(page);
	await expect(slices(page).nth(2)).toHaveAccessibleName('Join Strings');
	await page.keyboard.press('2');
	await expect(pie(page)).toHaveCount(0);
	await expect(nodes(page, 'Join Strings')).toHaveCount(joins + 1);

	// Held past a tap, letting go toward a slice picks it.
	await openPie(page, 500, 300);
	await page.keyboard.down('Alt');
	await page.keyboard.down('q');
	const ring = (await page.locator('.pie-ring').boundingBox())!;
	await page.mouse.move(ring.x + ring.width / 2, ring.y + ring.height / 2 + 80);
	await expect(pie(page).locator('.pie-slice.is-active')).toHaveAccessibleName('Join Strings');
	await page.waitForTimeout(300);
	await page.keyboard.up('q');
	await page.keyboard.up('Alt');
	await expect(pie(page)).toHaveCount(0);
	await expect(nodes(page, 'Join Strings')).toHaveCount(joins + 2);

	// The Add menu's items offer Remove now.
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('Join Strings');
	await page.getByRole('menuitem', { name: /^Join Strings/ }).first().click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Remove from Quick Menu', exact: true }).click();
	await expect.poll(async () => (await wedges(request, 'node'))[2]).toBeNull();
});

test("a top bar item's right-click adds it to Global's, and with eight Add is greyed, saying why", async ({ page, request }) => {
	await openLayout(page);
	await freeBottom(page, request);
	await page.getByRole('button', { name: 'File', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Export Backup…', exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Add to Quick Menu', exact: true }).click();
	await expect.poll(async () => (await wedges(request, 'global'))[2]).toBe('top:file/backup');

	await page.getByRole('button', { name: 'File', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Import…', exact: true }).click({ button: 'right' });
	const add = page.getByRole('menuitem', { name: 'Add to Quick Menu', exact: true });
	await expect(add).toBeDisabled();
	await expect(add).toHaveAttribute('data-tooltip', 'The Quick Menu is full: remove one of its eight first');
	await page.keyboard.press('Escape');
	await page.keyboard.press('Escape');

	// A node's too, while the Node Editor follows Global's; and the pie runs what was added.
	await nodes(page, 'Join Strings').first().click({ button: 'right', position: { x: 20, y: 10 } });
	await expect(page.getByRole('menuitem', { name: 'Add to Quick Menu', exact: true })).toBeDisabled();
	await page.keyboard.press('Escape');
	await openPie(page);
	await expect(slices(page).nth(2)).toHaveAccessibleName('Export Backup…');
});

test("Preferences' Pies sets a wedge from a search, a command for Global's and a node type for the Node Editor's", async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Pies', exact: true }).click();

	// Global's bottom: typing narrows at once, Enter picks the closest.
	await prefs.getByRole('button', { name: /^Bottom \(2\)/ }).click();
	const picker = page.getByRole('dialog', { name: 'Choose the Bottom (2) wedge' });
	await expect(picker.getByRole('option', { name: /^Empty/ })).toBeVisible();
	// Every one of Global's defaults can be picked again, with no header menu of Preferences' own.
	for (const name of ['Undo', 'Redo', 'Command Palette…', 'Maximize Area', 'Toggle Full Screen Area', 'Preferences…', 'Dictate', 'Record Voice Note', 'Close Area', 'Vertical Split']) {
		await picker.getByRole('combobox').fill(name);
		await expect(picker.getByRole('option', { name: new RegExp(`^${name}`) }).first()).toBeVisible();
	}
	await picker.getByRole('combobox').fill('export backup');
	await expect(picker.getByRole('option').first()).toContainText('Export Backup…');
	await page.keyboard.press('Enter');
	await expect(picker).toBeHidden();
	await expect.poll(async () => (await wedges(request, 'global'))[2]).toBe('top:file/backup');
	await expect(prefs.getByRole('button', { name: 'Bottom (2): Export Backup…' })).toBeVisible();

	// The Node Editor's top left: its nodes, by their Add menu's menus; Esc closes unchanged.
	await prefs.getByRole('combobox', { name: 'Quick menu of' }).click();
	await page.getByRole('option', { name: /^Node Editor/ }).click();
	await prefs.getByRole('button', { name: /^Top Left \(7\)/ }).click();
	const nodePicker = page.getByRole('dialog', { name: 'Choose the Top Left (7) wedge' });
	await page.keyboard.press('Escape');
	await expect(nodePicker).toBeHidden();
	expect(await wedges(request, 'node')).toEqual([]);
	await prefs.getByRole('button', { name: /^Top Left \(7\)/ }).click();
	await nodePicker.getByRole('combobox').fill('join strings');
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('ArrowUp');
	await expect(nodePicker.getByRole('option', { selected: true })).toContainText('Join Strings');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await wedges(request, 'node'))[4]).toMatch(/^add:/);
	expect((await wedges(request, 'node'))[2]).toBe('top:file/backup'); // started from Global's
	await page.keyboard.press('Escape');
	await expect(prefs).toBeHidden();

	await openPie(page);
	await expect(slices(page).nth(4)).toHaveAccessibleName('Join Strings');
	await expect(slices(page).nth(2)).toHaveAccessibleName('Export Backup…');
});

test('Edit › Command Palette… opens the palette, as F3 does', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	const item = page.getByRole('menuitem', { name: 'Command Palette… F3', exact: true });
	await expect(item).toContainText('F3');
	await item.click();
	await expect(page.getByRole('dialog', { name: 'Command Palette' })).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(page.getByRole('dialog', { name: 'Command Palette' })).toBeHidden();
});

test('a wedge whose name is cut short shows it whole in the centre, in Preferences and the pie (E93)', async ({ page, request }) => {
	const long = 'Export Everything as a Backup and Then Some More';
	await openLayout(page);
	// Once the page has saved what it's seen of What's New, so it doesn't open after the reload.
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).whats_new).toBeTruthy();
	const layout = await (await request.get('/api/layout')).json();
	const global = [...(layout.interface?.quick_menu?.global ?? Array(8).fill(null))];
	global[4] = { id: 'test:long', label: long, icon: 'lucide:archive' };
	layout.interface = { ...layout.interface, quick_menu: { ...layout.interface?.quick_menu, global } };
	await putLayout(page, request, layout);
	await page.reload();
	// The page opens on the layout's saved tab, which may not be Layout's: the pie wants its node editor.
	await page.getByRole('tab', { name: 'Layout' }).click();

	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByText('Interface', { exact: true }).first().click();
	await prefs.getByRole('tab', { name: 'Pies', exact: true }).click();
	const ring = prefs.getByRole('group', { name: 'Quick menu wedges' });
	const centre = ring.locator('.pie-centre');
	await expect(centre).toHaveText('Global');
	const slot = prefs.getByRole('button', { name: /^Top Left \(7\)/ });
	// Its wedge cuts it short; pointed at, the centre has it whole, with no "…".
	const label = slot.locator('.pie-label');
	expect(await label.evaluate((el) => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)).toBe(true);
	await slot.hover();
	await expect(centre).toHaveText(long);
	// A name that fits leaves the centre as it was.
	await prefs.getByRole('button', { name: /^Left \(4\)/ }).hover();
	await expect(centre).toHaveText('Global');
	await page.keyboard.press('Escape');
	await expect(prefs).toBeHidden();

	// The pie names the slice pointed at in full too.
	await openPie(page);
	const top = pie(page).getByRole('menuitem', { name: long });
	const box = (await top.boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await expect(pie(page).locator('.pie-name')).toHaveText(long);
});

test('the pie\'s centre names an item without its trailing "…" (E93)', async ({ page }) => {
	await openLayout(page);
	await openPie(page);
	const item = pie(page).getByRole('menuitem', { name: 'Command Palette…' });
	const box = (await item.boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await expect(pie(page).locator('.pie-centre .pie-name')).toHaveText('Command Palette');
});

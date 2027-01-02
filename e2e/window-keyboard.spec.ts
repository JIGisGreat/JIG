/* The window by keyboard and for assistive technology (docs/editors/window/forms.md#keyboard):
   dialogs keep focus and give it back, a name's dialog gives its field the caret, the palette
   keeps Tab and waits for an Enter's answer, pop-outs are reached by Tab, lists and the tabs
   are one Tab stop each, area dividers move by key, the status bar announces only what's said,
   and the focus ring is solid. */

import type { Page } from '@playwright/test';
import { expect, openLayout, overCanvas, putLayout, test } from './fixtures.ts';

const topBar = (page: Page) => page.getByRole('toolbar', { name: 'Top bar' });
const focusedIn = (page: Page, selector: string) => page.evaluate((s) => !!document.activeElement?.closest(s), selector);

test('a dialog keeps Tab inside it, and gives focus back to what opened it as it closes', async ({ page }) => {
	await openLayout(page);
	const jig = topBar(page).getByRole('button', { name: 'JIG', exact: true });
	await jig.click();
	await page.getByRole('menuitem', { name: 'About JIG' }).click();
	const about = page.getByRole('dialog', { name: 'About JIG' });
	await expect(about).toBeVisible();
	for (let i = 0; i < 30; i++) await page.keyboard.press('Tab');
	expect(await focusedIn(page, '[role="dialog"]')).toBe(true);
	await page.keyboard.press('Escape');
	await expect(about).toBeHidden();
	await expect(jig).toBeFocused();

	// Preferences, with many more stops than About, keeps them too.
	await topBar(page).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Preferences…/ }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await expect(prefs).toBeVisible();
	for (let i = 0; i < 60; i++) await page.keyboard.press('Tab');
	expect(await focusedIn(page, '[role="dialog"]')).toBe(true);
	await page.keyboard.press('Escape');
});

test("Save Workspace… gives its name the caret, so Enter saves at once", async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Save Workspace/ }).click();
	const name = page.getByRole('dialog', { name: 'Save Workspace' }).getByRole('textbox', { name: 'Name' });
	await expect(name).toBeFocused();
	await page.keyboard.type('Kept by key');
	await page.keyboard.press('Enter');
	await expect.poll(async () => ((await (await request.get('/api/workspaces')).json()).workspaces as { name: string }[]).some((w) => w.name === 'Kept by key')).toBe(true);
});

test('a dialog asking for a name gives it the caret, its name selected, and Esc closes it from there (QA-137)', async ({ page }) => {
	await openLayout(page);
	const selected = (field: ReturnType<Page['getByRole']>) => field.evaluate((el: HTMLInputElement) => el.selectionStart === 0 && el.selectionEnd === el.value.length && el.value.length > 0);

	// Save Workspace…
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Save Workspace/ }).click();
	const save = page.getByRole('dialog', { name: 'Save Workspace' });
	await expect(save.getByRole('textbox', { name: 'Name' })).toBeFocused();
	expect(await selected(save.getByRole('textbox', { name: 'Name' }))).toBe(true);
	await page.keyboard.press('Escape');
	await expect(save).toBeHidden();

	// The file dialog's name, saving; Esc closes it though the field keeps its keys.
	await topBar(page).getByRole('button', { name: 'File', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Export Workflow…' }).click();
	const exporting = page.getByRole('dialog', { name: /^Export “/ });
	await expect(exporting.getByRole('textbox', { name: 'File name' })).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(exporting).toBeHidden();

	// A name asked as something's made: New Catalogue… from a resource's sidebar.
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	await page.getByRole('listbox', { name: 'Resources' }).getByRole('option').first().click();
	await page.getByRole('complementary', { name: 'Resource' }).getByRole('combobox', { name: /^Catalogue/ }).first().click();
	await page.getByRole('option', { name: 'New Catalogue…' }).click();
	const ask = page.getByRole('dialog', { name: 'New Catalogue' });
	await expect(ask.getByRole('textbox', { name: 'Name' })).toBeFocused();
	// The Catalogue list it was picked from is gone first (its fade takes the next Esc).
	await expect(page.locator('.picker-panel')).toHaveCount(0);
	expect(await selected(ask.getByRole('textbox', { name: 'Name' }))).toBe(true);
	await page.keyboard.press('Escape');
	await expect(ask).toBeHidden();

	// Preferences' search takes it too: Esc clears what's typed, then closes.
	await topBar(page).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Preferences…/ }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	const search = prefs.getByRole('searchbox', { name: 'Search Preferences' });
	await expect(search).toBeFocused();
	await page.keyboard.type('scale');
	await page.keyboard.press('Escape');
	await expect(search).toHaveValue('');
	await expect(prefs).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(prefs).toBeHidden();
});

test('the command palette keeps Tab, and runs an Enter typed before Find Anything answers', async ({ page, request }) => {
	expect((await request.post('/api/tasks', { data: { title: 'Garden prompt seven' } })).ok()).toBe(true);
	await openLayout(page);
	// Find Anything answers slowly.
	await page.route(/\/api\/search\?/, async (route) => {
		await new Promise((r) => setTimeout(r, 800));
		await route.continue();
	});
	await overCanvas(page);
	await page.keyboard.press('F3');
	const palette = page.getByRole('dialog', { name: 'Command Palette' });
	const field = palette.getByRole('combobox', { name: 'Search', exact: true });
	await expect(field).toBeFocused();
	await page.keyboard.press('Tab');
	expect(await focusedIn(page, '[role="dialog"]')).toBe(true);
	await page.keyboard.press('Shift+Tab');
	expect(await focusedIn(page, '[role="dialog"]')).toBe(true);

	await field.focus();
	await page.keyboard.type('garden prompt seven');
	await page.keyboard.press('Enter');
	// It waited for the answer, then opened the task.
	await expect(palette).toBeHidden();
	await expect(page.getByText('Garden prompt seven').first()).toBeVisible();
});

test("the tray's pop-up and the speaker's are reached by Tab, and Esc gives focus back", async ({ page }) => {
	await openLayout(page);
	const bell = topBar(page).getByRole('button', { name: 'Notifications' });
	await bell.focus();
	await page.keyboard.press('Enter');
	const tray = page.getByRole('dialog', { name: 'Notifications' });
	await expect(tray).toBeVisible();
	expect(await focusedIn(page, '.popover-panel')).toBe(true);
	await expect(tray.getByRole('switch', { name: 'Do Not Disturb' }).or(tray.getByRole('checkbox', { name: 'Do Not Disturb' }))).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(tray).toBeHidden();
	await expect(bell).toBeFocused();

	const speaker = topBar(page).getByRole('button', { name: 'Volume' });
	await speaker.focus();
	await page.keyboard.press('Enter');
	const volume = page.getByRole('dialog', { name: 'Volume' });
	await expect(volume).toBeVisible();
	expect(await focusedIn(page, '.popover-panel')).toBe(true);
	await page.keyboard.press('Tab');
	await expect(volume.getByRole('slider', { name: 'Master Volume' })).toBeFocused();
});

test('the workspace tabs are one Tab stop, the arrow keys going between them', async ({ page }) => {
	await openLayout(page);
	const tabs = page.getByRole('tablist', { name: 'Workspaces' }).getByRole('tab');
	await expect(tabs.and(page.locator('[tabindex="0"]'))).toHaveCount(1);
	const layoutTab = page.getByRole('tab', { name: 'Layout' });
	await expect(layoutTab).toHaveAttribute('tabindex', '0');
	// Reached by Tab from the menu before them, onto the tab shown.
	await topBar(page).getByRole('button', { name: 'Help', exact: true }).focus();
	await page.keyboard.press('Tab');
	await expect(layoutTab).toBeFocused();
	await page.keyboard.press('ArrowLeft');
	await expect(page.getByRole('tab', { name: 'Home' })).toBeFocused();
	await page.keyboard.press('End');
	await expect(tabs.last()).toBeFocused();
	// Moving focus doesn't show another workspace; Enter does.
	await expect(layoutTab).toHaveAttribute('aria-selected', 'true');

	// A tab clicked keeps focus, but the keys then go to the area under the pointer.
	await layoutTab.click();
	await overCanvas(page);
	await page.keyboard.press('Home');
	await expect(layoutTab).toBeFocused();
});

test("the Resource Manager's list is one Tab stop, coming in on the selected row", async ({ page, request }) => {
	await openLayout(page);
	const layout = await (await request.get('/api/layout')).json();
	const ws = layout.workspaces.find((w: { name: string }) => w.name === 'Layout');
	ws.root = { kind: 'area', id: 'a-rm', type: 'assets', spaces: {} };
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	const rows = list.getByRole('option');
	await expect(rows.nth(3)).toBeVisible();
	await rows.nth(2).click();
	await expect(rows.nth(2)).toBeFocused();
	// The arrows move focus (and the selection, with the pointer over the area). One Tab leaves the list from any item, and Shift+Tab comes back in on the
	// selected one: the Thumbnails' grid, then the List.
	for (const display of ['Thumbnails', 'List']) {
		if (display === 'List') {
			await page.getByRole('toolbar', { name: 'Resource Manager header' }).getByRole('button', { name: 'View', exact: true }).click();
			await page.getByRole('menuitem', { name: 'List', exact: true }).click();
			await rows.nth(2).click();
		}
		await page.keyboard.press(display === 'List' ? 'ArrowDown' : 'ArrowRight');
		await expect(rows.nth(3)).toBeFocused();
		await page.keyboard.press('Tab');
		expect(await focusedIn(page, '[role="listbox"]')).toBe(false);
		await page.keyboard.press('Shift+Tab');
		await expect(list.locator('[role="option"][aria-selected="true"]')).toBeFocused();
	}
});

test('an area divider is reached by Tab and moved by the arrow keys', async ({ page }) => {
	await openLayout(page);
	const divider = page.getByRole('separator', { name: 'Resize the areas above and below' }).first();
	await divider.focus();
	await expect(divider).toBeFocused();
	const before = Number(await divider.getAttribute('aria-valuenow'));
	await page.keyboard.press('ArrowUp');
	await expect.poll(async () => Number(await divider.getAttribute('aria-valuenow'))).toBe(before - 5);
	await page.keyboard.press('Shift+ArrowDown');
	await expect.poll(async () => Number(await divider.getAttribute('aria-valuenow'))).toBe(before - 4);
	// Its ring is a solid one, not only a glow.
	const ring = await divider.evaluate((el) => getComputedStyle(el).boxShadow);
	expect(ring).toMatch(/0px 0px 0px 2px/);
});

test('the status bar announces what a run or the window says, not its hints', async ({ page }) => {
	await openLayout(page);
	const bar = page.locator('.sb');
	await expect(bar).not.toHaveAttribute('role', 'status');
	await expect(bar.locator('[role="status"]')).toHaveCount(1);
	await expect(bar.locator('.sb-hints [role="status"]')).toHaveCount(0);
});

test('the same message twice is one toast, counted', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Control+Shift+Space');
	await page.keyboard.press('Control+Shift+Space');
	const toast = page.locator('.toast', { hasText: 'Put the caret in a text field first' });
	await expect(toast).toHaveCount(1);
	await expect(toast).toContainText('×2');
});

test("Esc in a field that handles it itself doesn't close the pop-up window, or save what was typed (QA-168)", async ({ page, request }) => {
	const pad = (n: number) => String(n).padStart(2, '0');
	const d = new Date();
	const today = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
	await request.post('/api/calendar-events', { data: { title: 'Esc test', start: `${today}T23:00`, end: `${today}T23:30`, description: 'Original words' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Calendar', exact: true }).click();
	const area = page.getByRole('region', { name: 'Calendar', exact: true });
	await area.hover();
	await page.keyboard.press('4');
	await area.locator('[data-key]').filter({ hasText: 'Esc test' }).first().dblclick();
	const popup = page.getByRole('dialog', { name: 'Event' });
	await expect(popup).toBeVisible();
	await popup.getByRole('button', { name: 'Edit', exact: true }).click();
	const field = popup.getByRole('textbox', { name: 'Description' });
	await field.fill('Changed words');
	const saved = async () => ((await (await request.get('/api/calendar-events')).json()) as { events?: { title: string; description: string }[] }).events?.find((e) => e.title === 'Esc test')?.description;
	expect(await saved()).toBe('Original words');
	await page.keyboard.press('Escape');
	// The field put its text back; the pop-up is still there, and nothing was saved.
	await expect(popup).toBeVisible();
	await expect(field).toBeHidden();
	expect(await saved()).toBe('Original words');
	// With nothing using it, Esc closes the pop-up.
	await page.keyboard.press('Escape');
	await expect(popup).toBeHidden();
});

test('a pop-up opened with the pointer keeps focus where it was; opened by key it takes it', async ({ page }) => {
	await openLayout(page);
	const bell = topBar(page).getByRole('button', { name: 'Notifications' });
	await bell.click();
	const tray = page.getByRole('dialog', { name: 'Notifications' });
	await expect(tray).toBeVisible();
	expect(await focusedIn(page, '.popover-panel')).toBe(false);
});

test('a text field is left to the page until it holds a letter, then takes its direction from it', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Save Workspace/ }).click();
	const name = page.getByRole('dialog', { name: 'Save Workspace' }).getByRole('textbox', { name: 'Name' });
	await name.fill('');
	await expect(name).not.toHaveAttribute('dir', 'auto');
	await name.fill('12');
	await expect(name).not.toHaveAttribute('dir', 'auto');
	await name.fill('ab');
	await expect(name).toHaveAttribute('dir', 'auto');
});

/** The text of the item a menu's keys point at, or an option a dropdown's do. */
const pointedAt = (page: Page, selector: string) =>
	page.evaluate((s) => {
		const id = document.querySelector(s)?.getAttribute('aria-activedescendant');
		return id ? (document.getElementById(id)?.textContent?.trim() ?? null) : null;
	}, selector);

test('a dropdown is opened, moved through and picked from by the arrow keys (H206)', async ({ page }) => {
	await openLayout(page);
	await topBar(page).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Preferences…/ }).click();
	await page.getByRole('searchbox', { name: 'Search Preferences' }).fill('hours');
	const hours = page.getByRole('dialog', { name: 'Preferences' }).getByRole('combobox', { name: 'Hours', exact: true });
	await hours.focus();
	// Down opens it on the option chosen; the trigger keeps focus and names the one pointed at.
	await page.keyboard.press('ArrowDown');
	await expect(page.getByRole('listbox', { name: 'Hours' })).toBeVisible();
	await expect(hours).toBeFocused();
	await expect.poll(async () => pointedAt(page, `#${await hours.getAttribute('id')}`)).toBe('As the Language Has It');
	await page.keyboard.press('ArrowDown');
	await expect.poll(async () => pointedAt(page, `#${await hours.getAttribute('id')}`)).toBe('12-Hour');
	await page.keyboard.press('Enter');
	await expect(page.getByRole('listbox', { name: 'Hours' })).toBeHidden();
	await expect(hours).toContainText('12-Hour');
	await expect(hours).toBeFocused();
	// Up goes round from the first to the last, and Space picks.
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('Home');
	await page.keyboard.press('ArrowUp');
	await expect.poll(async () => pointedAt(page, `#${await hours.getAttribute('id')}`)).toBe('24-Hour');
	await page.keyboard.press(' ');
	await expect(hours).toContainText('24-Hour');
	// Escape closes it without picking, focus staying on the trigger.
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('Escape');
	await expect(page.getByRole('listbox', { name: 'Hours' })).toBeHidden();
	await expect(hours).toContainText('24-Hour');
	await expect(hours).toBeFocused();
});

test('a right-click menu opened by key is moved through by the arrows, into a submenu and out (H209)', async ({ page }) => {
	await openLayout(page);
	const bell = topBar(page).getByRole('button', { name: 'Notifications' });
	await bell.focus();
	await page.keyboard.press('Shift+F10');
	const menu = page.getByRole('menu', { name: 'Top Bar' });
	await expect(menu).toBeVisible();
	const pointed = () => pointedAt(page, '.pm:not(.pm-sub)');
	const pointsAt = (text: string) => expect.poll(pointed).toBe(text);
	expect(await pointed()).toBeNull();
	await page.keyboard.press('ArrowDown');
	expect(await pointed()).toBe('JIG');
	// Up from the first goes round to the last.
	await page.keyboard.press('ArrowUp');
	expect(await pointed()).toBe('Add Workspace…');
	await page.keyboard.press('Home');
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('ArrowDown');
	expect(await pointed()).toBe('Edit');
	// Right opens Edit's submenu on its first item; Left closes it, back on Edit.
	await page.keyboard.press('ArrowRight');
	const edit = page.getByRole('menu', { name: 'Edit', exact: true });
	await expect(edit).toBeVisible();
	const first = (await edit.getByRole('menuitem').and(page.locator(':not([aria-disabled="true"])')).first().textContent())?.trim();
	expect(await pointed()).toBe(first);
	await page.keyboard.press('ArrowLeft');
	await expect(edit).toBeHidden();
	expect(await pointed()).toBe('Edit');
	// Enter opens it too; the arrows go to Preferences…, and Enter picks it.
	await page.keyboard.press('Enter');
	await expect(edit).toBeVisible();
	for (let i = 0; i < 30 && !(await pointed())?.startsWith('Preferences…'); i++) await page.keyboard.press('ArrowDown');
	await page.keyboard.press('Enter');
	await expect(page.getByRole('dialog', { name: 'Preferences' })).toBeVisible();
	await expect(menu).toBeHidden();
	await page.keyboard.press('Escape');
	// Escape closes a menu and gives focus back to what had it.
	await bell.focus();
	await page.keyboard.press('Shift+F10');
	await expect(menu).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(menu).toBeHidden();
	await expect(bell).toBeFocused();
});

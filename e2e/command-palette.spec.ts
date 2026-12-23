/* The command palette (docs/editors/window/commands.md#command-palette): F3 or Ctrl+K, the menus of
   the area under the pointer and the top bar's, found with their paths. */

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { expect, openLayout, overCanvas, test } from './fixtures.ts';

const palette = (page: Page) => page.getByRole('dialog', { name: 'Command Palette' });
const field = (page: Page) => palette(page).getByRole('combobox', { name: 'Search', exact: true });
const listed = (page: Page) => palette(page).getByRole('listbox', { name: 'Results' });
const option = (page: Page, name: string | RegExp, exact = false) => palette(page).getByRole('option', { name, exact });

test("F3 finds the area's menu items with their paths, and runs one there", async ({ page }) => {
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	await expect(nodes.first()).toBeVisible();
	const before = await nodes.count();
	await overCanvas(page);
	await page.keyboard.press('F3');
	await expect(field(page)).toBeFocused();
	// While empty, the node editor's menus are listed under its name, then the top bar's.
	await expect(palette(page).getByText('Node Editor', { exact: true })).toBeVisible();
	await expect(palette(page).getByText('Top Bar', { exact: true })).toBeVisible();

	await field(page).fill('create task');
	const item = option(page, /^Create Task/).first();
	await expect(item).toContainText('Add ›');
	await page.keyboard.press('Enter');
	await expect(palette(page)).toBeHidden();
	await expect(nodes).toHaveCount(before + 1);
});

test("Ctrl+K finds the top bar's items, runs them, and closes again", async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Control+k');
	await field(page).fill('prefs');
	await expect(option(page, /^Preferences…/)).toContainText('Edit');
	// Preferences the editor type is first, and the list opened under a still pointer doesn't
	// move the highlight to what's under it: the arrows reach the command (H77).
	await expect(option(page, /^Preferences/).first()).toContainText('Editor Type');
	await page.keyboard.press('ArrowDown');
	await expect(option(page, /^Preferences…/)).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('Enter');
	await expect(page.getByRole('dialog', { name: 'Preferences' })).toBeVisible();
	await page.keyboard.press('Escape');

	// A disabled item is shown but not run: nothing to undo yet.
	await overCanvas(page);
	await page.keyboard.press('Control+k');
	await field(page).fill('undo');
	const undo = option(page, /^Undo\b/).first();
	await expect(undo).toHaveAttribute('aria-disabled', 'true');
	await undo.click({ force: true });
	await expect(palette(page)).toBeVisible();

	// The same key closes it, and so does Esc.
	await page.keyboard.press('Control+k');
	await expect(palette(page)).toBeHidden();
	await page.keyboard.press('F3');
	await expect(palette(page)).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(palette(page)).toBeHidden();
});

test("The window's own: workspaces, editor types and Preferences' pages, Recent first", async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('F3');
	await field(page).fill('themes');
	// The Theme Editor's type may come first: the page is picked by its name.
	await expect(option(page, /^Themes/).first()).toContainText('Preferences');
	await option(page, /^Themes/).first().click();
	await expect(page.getByRole('dialog', { name: 'Preferences' }).getByRole('tab', { name: 'Themes' })).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('Escape');

	// Picked last, it's first while the field is empty, under Recent.
	await overCanvas(page);
	await page.keyboard.press('F3');
	await expect(palette(page).getByText('Recent', { exact: true })).toBeVisible();
	await expect(palette(page).getByRole('option').first()).toContainText('Themes');

	// Another editor type for the area under the pointer.
	await field(page).fill('text editor');
	await expect(option(page, /^Text Editor/).first()).toContainText('Editor Type');
	await page.keyboard.press('Enter');
	await expect(page.locator('.svelte-flow')).toHaveCount(0);

	// Another workspace to switch to: Home, here. Opened again at once, it isn't closed by the
	// last close's event, which comes a task later (B78).
	await page.keyboard.press('Control+k');
	await field(page).fill('home');
	await option(page, /^Home/).filter({ hasText: 'Workspace' }).click();
	await expect(page.locator('.tb-tab.is-active')).toHaveClass(/is-home/);
});

test("What's been made, after the commands, grouped by kind and opened in its editor", async ({ page }) => {
	await openLayout(page);
	const { request } = page;
	expect((await request.post('/api/agents', { data: { name: 'Garden Planner' } })).ok()).toBe(true);
	const list = await (await request.post('/api/task-lists', { data: { name: 'Allotment' } })).json();
	await request.post('/api/tasks', { data: { title: 'Water the garden', list: list.id } });

	await overCanvas(page);
	await page.keyboard.press('F3');
	await field(page).fill('garden');
	// The node editor's Add menu has the agent too, as a node: the one found is under Agents.
	await expect(palette(page).getByText('Agents', { exact: true })).toBeVisible();
	await expect(palette(page).getByText('Tasks', { exact: true })).toBeVisible();
	await option(page, 'Garden Planner', true).click();
	await expect(palette(page)).toBeHidden();
	await expect(page.getByRole('tree', { name: 'Agents' }).getByRole('treeitem', { name: /^Garden Planner/ })).toHaveAttribute('aria-selected', 'true');

	// A kind and a colon find that kind alone, all of it while nothing follows.
	await page.keyboard.press('Control+k');
	await field(page).fill('task list:');
	await expect(option(page, 'Allotment', true)).toBeVisible();
	await expect(option(page, 'Garden Planner', true)).toHaveCount(0);
	await field(page).fill('task list: allot');
	await option(page, 'Allotment', true).click();
	await expect(page.getByText('Water the garden').first()).toBeVisible();

	// And the commands' word, the menus alone.
	await page.keyboard.press('Control+k');
	await field(page).fill('commands: garden');
	await expect(listed(page).getByText('No results for "commands: garden"')).toBeVisible();
	await expect(palette(page).getByRole('status')).toHaveText('No results for "commands: garden"');
});

test("The highlight stays on its command as what's been made arrives under it (B80)", async ({ page }) => {
	await openLayout(page);
	expect((await page.request.post('/api/agents', { data: { name: 'Save Planner' } })).ok()).toBe(true);
	let answer = () => {};
	const held = new Promise<void>((r) => (answer = r));
	await page.route('**/api/search?*', async (route) => { await held; await route.continue(); });

	await overCanvas(page);
	await page.keyboard.press('F3');
	await field(page).fill('save');
	await page.keyboard.press('ArrowDown');
	const chosen = palette(page).locator('[role=option][aria-selected=true]');
	const label = (await chosen.textContent()) ?? '';
	answer();
	await expect(option(page, 'Save Planner', true)).toBeVisible();
	await expect(chosen).toHaveText(label);
});

test('Files and folders by name, a text opened in a Text Editor and a folder in a File Browser', async ({ page }) => {
	await openLayout(page);
	const put = await page.request.put('/api/files/text', { data: { path: 'Seed packets/Sowing plan.md', text: 'Beans after the frost' } });
	expect(put.ok()).toBe(true);

	await overCanvas(page);
	await page.keyboard.press('F3');
	await field(page).fill('file: sowing');
	await expect(palette(page).getByText('Files', { exact: true })).toBeVisible();
	await option(page, /^Sowing plan\.md/).click();
	await expect(palette(page)).toBeHidden();
	await expect(page.getByText('Beans after the frost')).toBeVisible();

	await page.keyboard.press('Control+k');
	await field(page).fill('folder: seed pack');
	await option(page, /^Seed packets/).click();
	await expect(page.getByText('Sowing plan.md').first()).toBeVisible();
});

test('Read as it is used: a combobox naming its active option, its groups labelled (B86)', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('F3');
	const box = field(page);
	await expect(box).toHaveAttribute('aria-expanded', 'true');
	await expect(palette(page).getByRole('group', { name: 'Top Bar' })).toBeVisible();
	await expect(palette(page).getByRole('group', { name: 'Top Bar' }).getByRole('option').first()).toBeVisible();

	// The commands alone, so nothing found arrives under them as the arrows move.
	await box.fill('commands: e');
	await expect(palette(page).getByRole('status')).toHaveText(/^\d+ results/);
	const named = async () => palette(page).locator(`[id="${await box.getAttribute('aria-activedescendant')}"]`);
	await expect(await named()).toHaveAttribute('aria-selected', 'true');
	const was = await box.getAttribute('aria-activedescendant');
	await page.keyboard.press('ArrowDown');
	await expect(box).not.toHaveAttribute('aria-activedescendant', was ?? '');
	await expect(await named()).toHaveAttribute('aria-selected', 'true');
	await expect(palette(page).locator('[role=option][aria-selected=true]')).toHaveCount(1);
});

test('A modal without making the page inert: focus kept in it and given back, the page hidden (E118)', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	const file = page.getByRole('button', { name: 'File', exact: true }).first();
	await file.focus();
	await page.keyboard.press('F3');
	await expect(field(page)).toBeFocused();
	await expect(palette(page)).toHaveAttribute('aria-modal', 'true');
	// The window behind is hidden from assistive technology, never made inert.
	// The toasts stay heard, so what holds them is walked into: the window is hidden itself.
	const hidden = (sel: string) => page.locator(sel).first().evaluate((el) => !!el.closest('[aria-hidden=true]'));
	await expect.poll(() => hidden('.win')).toBe(true);
	expect(await hidden('.toaster')).toBe(false);
	await page.keyboard.press('Tab');
	await expect(field(page)).toBeFocused();
	await page.keyboard.press('Shift+Tab');
	await expect(field(page)).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(palette(page)).toBeHidden();
	await expect.poll(() => hidden('.win')).toBe(false);
	await expect(file).toBeFocused();
	// A click outside closes it too.
	await overCanvas(page);
	await page.keyboard.press('F3');
	await expect(field(page)).toBeFocused();
	await page.mouse.click(20, 800);
	await expect(palette(page)).toBeHidden();
});

test("What's been made says how many more of a kind, and which kinds it couldn't search (H50)", async ({ page }) => {
	await openLayout(page);
	for (let i = 1; i <= 7; i++) {
		expect((await page.request.post('/api/agents', { data: { name: `Pepper Picker ${i}` } })).ok()).toBe(true);
	}
	await overCanvas(page);
	await page.keyboard.press('F3');
	await field(page).fill('pepper picker');
	const agents = palette(page).getByRole('group', { name: 'Agents' });
	await expect(agents.getByRole('option')).toHaveCount(5);
	await expect(listed(page).getByText('2 more: type agent: to list them')).toBeVisible();
	await expect(palette(page).getByRole('status')).toContainText('2 more: type agent: to list them');
	await field(page).fill('agent: pepper picker');
	await expect(agents.getByRole('option')).toHaveCount(7);
	await expect(listed(page).getByText(/more: type/)).toHaveCount(0);
	await page.keyboard.press('Escape');

	// Narrowed to a kind with more than fifty, and the database down: as Find Anything answers then.
	await page.route('**/api/search?*', async (route) => {
		const res = await route.fetch();
		const body = await res.json();
		await route.fulfill({ response: res, json: { ...body, found: { ...body.found, agent: 60 }, unsearched: ['chat', 'event'] } });
	});
	await overCanvas(page);
	await page.keyboard.press('F3');
	await field(page).fill('agent: pepper picker');
	await expect(listed(page).getByText('53 more: type to narrow the list')).toBeVisible();
	await expect(listed(page).getByText('Chats and Events couldn’t be searched: the database can’t be reached.')).toBeVisible();
});

test('Themes open in the Theme Editor and fonts selected in the Resource Manager (H74)', async ({ page }) => {
	await openLayout(page);
	const { request } = page;
	expect((await request.post('/api/themes', { data: { name: 'Harbour Fog' } })).ok()).toBe(true);
	const ttf = readFileSync(join(process.cwd(), 'node_modules', 'pdfjs-dist', 'standard_fonts', 'LiberationSans-Regular.ttf'));
	const font = await (await request.post('/api/fonts/upload?name=LiberationSans-Regular.ttf', { data: ttf })).json();

	await overCanvas(page);
	await page.keyboard.press('F3');
	await field(page).fill('harbour');
	await expect(palette(page).getByText('Themes', { exact: true })).toBeVisible();
	await option(page, 'Harbour Fog', true).click();
	await expect(page.getByRole('textbox', { name: 'Theme name' })).toHaveValue('Harbour Fog');

	await page.keyboard.press('Control+k');
	await field(page).fill('font: liberation');
	await option(page, 'Liberation Sans', true).click();
	await expect(palette(page)).toBeHidden();
	await expect(page.locator(`.rm-main [data-key="${font.key}"]`)).toHaveAttribute('aria-selected', 'true');
});

/* The top bar and the status bar (docs/editors/window/workspaces.md#workspaces, #status-bar): their
   menus, right-click, and the workspace tabs, with what finished in them. */

import { expect, make, menu, openLayout, overCanvas, test } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const tabs = (page: Page) => page.getByRole('tablist', { name: 'Workspaces' }).getByRole('tab');

/** The saved layout's workspaces, as the engine has them. */
const saved = async (request: APIRequestContext) =>
	((await (await request.get('/api/layout')).json()).workspaces ?? []) as { name: string; icon?: string | null }[];

test('Preferences is in the Edit menu, and About in the JIG menu (f42c 652f)', async ({ page }) => {
	await openLayout(page);
	await expect(page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Preferences' })).toHaveCount(0);

	await menu(page, 'Edit', 'Preferences…');
	await expect(page.getByRole('dialog', { name: 'Preferences' })).toBeVisible();
	await page.keyboard.press('Escape');

	await menu(page, 'JIG', 'About JIG');
	const about = page.getByRole('dialog', { name: 'About JIG' });
	await expect(about).toContainText('Version');
	await expect(about).toContainText('Build');
	await expect(about).toContainText('Python');
	// Its licence, source code and notices are linked (H138).
	const { source } = (await (await page.request.get('/api/system')).json()) as { source: string };
	await expect(about.getByRole('link', { name: source })).toHaveAttribute('href', source);
	await expect(about.getByRole('link', { name: 'GNU AGPLv3 or later' })).toHaveAttribute('href', '/LICENSE');
	await expect(about.getByRole('link', { name: 'Notice', exact: true })).toHaveAttribute('href', '/NOTICE');
	await expect(about.getByRole('link', { name: 'Third-party licences' })).toHaveAttribute('href', '/licences.txt');

	// The acknowledgements are drawn once opened, and a group's compact list once it's opened (H139).
	await expect(about.getByRole('link', { name: 'SvelteKit' })).toHaveCount(0);
	await about.getByText('Acknowledgements', { exact: true }).click();
	await expect(about.getByRole('link', { name: 'SvelteKit' })).toHaveAttribute('href', 'https://svelte.dev/docs/kit');
	await expect(about.getByText('Inside the engine’s packages')).toBeVisible();
	await expect(about.getByRole('link', { name: 'aiohttp', exact: true })).toHaveCount(0);
	await about.getByText(/^And the packages they use \(\d+\)$/).nth(1).click();
	await expect(about.getByRole('link', { name: 'aiohttp', exact: true })).toBeVisible();
	if (process.env.ABOUT_SHOT) await about.screenshot({ path: process.env.ABOUT_SHOT });
});

test('right-clicking the top bar and the status bar opens their menus (ab49)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Top bar' }).click({ button: 'right', position: { x: 600, y: 10 } });
	await expect(page.getByRole('menuitem', { name: 'File', exact: true })).toBeVisible();
	await page.getByRole('menuitem', { name: 'Edit', exact: true }).hover();
	await expect(page.getByRole('menuitem', { name: 'Preferences…' })).toBeVisible();
	await page.keyboard.press('Escape');

	// The status bar's choices: hints go when Shortcut Hints is off.
	await page.locator('.svelte-flow__pane').hover();
	const status = page.getByRole('group', { name: 'Status bar' });
	await expect(status.locator('kbd').first()).toBeVisible();
	await status.click({ button: 'right', position: { x: 5, y: 5 } });
	await page.getByRole('menuitem', { name: /Shortcut Hints/ }).click();
	await page.locator('.svelte-flow__pane').hover();
	await expect(status.locator('kbd')).toHaveCount(0);
});

test('File › Add makes each kind and opens it in its editor, and the palette finds it (E95)', async ({ page, request }) => {
	await openLayout(page);
	// Add is File's submenu, in place of New Workflow and New Behaviour.
	await expect(page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Add', exact: true })).toHaveCount(0);
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'File', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: 'Add', exact: true })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: /^New / })).toHaveCount(0);
	await page.keyboard.press('Escape');

	await make(page, 'Behaviour');
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('textbox', { name: /name/i })).toHaveValue(/Behaviour/);

	await make(page, 'Agent');
	await expect(page.getByRole('toolbar', { name: 'Agents header' })).toBeVisible();
	await expect.poll(async () => ((await (await request.get('/api/agents')).json()).agents as { name: string }[]).map((a) => a.name)).toContain('New Agent');

	await make(page, 'Event');
	await expect(page.getByRole('toolbar', { name: 'Event header' }).getByRole('textbox', { name: /name|title/i })).toHaveValue('Event');
	// A page of one opens in a pop-up, here as anywhere.
	const popup = page.getByRole('dialog', { name: 'Event' });
	await expect(popup).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(popup).toBeHidden();

	await make(page, 'Text');
	await expect(page.getByRole('toolbar', { name: 'Text Editor header' })).toContainText('Text');

	// The palette finds them by the menu's name too.
	await page.getByRole('toolbar', { name: 'Top bar' }).hover();
	await page.keyboard.press('F3');
	const palette = page.getByRole('dialog', { name: 'Command Palette' });
	await palette.getByRole('combobox', { name: 'Search', exact: true }).fill('add contact');
	await expect(palette.getByRole('option', { name: /^Contact/ }).first()).toContainText('File › Add');
	await page.keyboard.press('Enter');
	await expect(page.getByRole('toolbar', { name: 'Contact header' }).getByRole('textbox', { name: /name/i })).toHaveValue('Contact');
});

test('Add Workspace makes a workspace of one editor (fcb1)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Add workspace' }).click();
	// A mega menu (E79): its tabs down the side, Editor's groups in columns.
	const add = page.getByRole('menu', { name: 'Add Workspace' });
	await expect(add.locator('.mega-tab')).toHaveText(['Editor', 'Canvas', 'Workspace', 'Duplicate Current']);
	await expect(add.getByRole('group', { name: 'Build' })).toBeVisible();
	await expect(add.locator('.mega-heading')).toHaveText(['Build', 'AI', 'Organize', 'Data', 'Media', 'System']);
	// Pointed at, the details say what it shows.
	await add.getByRole('menuitem', { name: 'Text Editor', exact: true }).hover();
	await expect(add.locator('.mega-details')).toContainText('Editor › Data');
	await add.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await expect(page.getByRole('tab', { name: 'Text Editor' })).toHaveAttribute('aria-selected', 'true');
	await expect(page.locator('[data-area]')).toHaveCount(1);
	await expect(page.getByRole('toolbar', { name: 'Text Editor header' })).toBeVisible();
});

test('Add Workspace: a saved workspace, by search, by key, and tabs that act (E79)', async ({ page }) => {
	await openLayout(page);
	const plus = page.getByRole('button', { name: 'Add workspace' });
	const add = page.getByRole('menu', { name: 'Add Workspace' });

	// The right-click menu's Add Workspace… opens the same menu, at the pointer (on the bar's empty
	// space while there are few tabs). Canvas, pointed at, holds one item doing what it does (E83),
	// and acts when clicked.
	await page.getByRole('toolbar', { name: 'Top bar' }).click({ button: 'right', position: { x: 600, y: 10 } });
	await page.getByRole('menuitem', { name: 'Add Workspace…' }).click();
	await add.getByRole('tab', { name: 'Canvas', exact: true }).hover();
	await expect(add.locator('.mega-item')).toHaveText(['New Canvas']);
	await add.locator('.mega-item').hover();
	await expect(add.locator('.mega-details')).toContainText('An empty canvas');
	await add.getByRole('tab', { name: 'Canvas', exact: true }).click();
	await expect(add).toHaveCount(0);
	await expect(tabs(page).last()).toHaveText('Canvas');
	await expect(page.getByRole('application', { name: 'Canvas' })).toBeVisible();

	// Workspace: the saved workspaces, the shipped ones among them, each with its icon.
	await plus.click();
	await add.getByRole('tab', { name: 'Workspace', exact: true }).click();
	await expect(add.getByRole('group', { name: 'Unassigned' })).toBeVisible();
	await add.getByRole('menuitem', { name: 'Compare', exact: true }).hover();
	await expect(add.locator('.mega-details')).toContainText('Areas:');
	await add.getByRole('menuitem', { name: 'Compare', exact: true }).click();
	await expect(tabs(page).last()).toHaveText('Compare');

	// Search, as the node editor's Add menu: typed, then Enter.
	await plus.click();
	await page.keyboard.type('calendar');
	await expect(add.getByRole('group', { name: 'Search results' }).getByRole('menuitem').first()).toContainText('Calendar');
	await page.keyboard.press('Enter');
	await expect(tabs(page).last()).toHaveText('Calendar');

	// Keys: Down through the tabs to Duplicate Current, whose details say what it does, and Enter.
	await plus.click();
	await add.getByRole('tab', { name: 'Editor', exact: true }).click();
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('ArrowDown');
	await expect(add.locator('.mega-details')).toContainText('A copy of “Calendar”');
	await page.keyboard.press('Enter');
	await expect(tabs(page).last()).toHaveText('Calendar.001');

	// Or Right into its one item, described the same, and Enter (E83).
	await plus.click();
	await add.getByRole('tab', { name: 'Editor', exact: true }).click();
	for (let i = 0; i < 3; i++) await page.keyboard.press('ArrowDown');
	await page.keyboard.press('ArrowRight');
	await expect(add.locator('.mega-item.is-active')).toHaveText('Duplicate Current');
	await expect(add.locator('.mega-details')).toContainText('A copy of “Calendar.001”');
	await page.keyboard.press('Enter');
	await expect(tabs(page).last()).toHaveText('Calendar.002');
});

test('a new workspace goes at the end, and tabs reorder by dragging (f8aa d7e9)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Add workspace' }).click();
	await page.getByRole('tab', { name: 'Workspace', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Compare', exact: true }).click();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await page.getByRole('button', { name: 'Add workspace' }).click();
	await page.getByRole('tab', { name: 'Workspace', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Assets', exact: true }).click();
	await expect(tabs(page)).toHaveText(['Home', 'Layout', 'Compare', 'Assets']);

	// Dropped on the left half of Layout, it goes before it, and a line there says so while
	// it's dragged (E35).
	const layout = page.getByRole('tab', { name: 'Layout' });
	const box = (await layout.boundingBox())!;
	const assets = (await page.getByRole('tab', { name: 'Assets' }).boundingBox())!;
	// Playwright gives a drag fewer dragovers than moves: one move to each place, and another.
	const to = async (x: number, y: number) => {
		await page.mouse.move(x, y);
		await page.mouse.move(x + 1, y);
	};
	await page.mouse.move(assets.x + assets.width / 2, assets.y + assets.height / 2);
	await page.mouse.down();
	await to(box.x + 10, box.y + box.height / 2);
	await expect(layout).toHaveClass(/lands-before/);
	// Beside itself, it wouldn't move: no line.
	await to(assets.x + assets.width - 6, assets.y + assets.height / 2);
	await expect(page.locator('.lands-before, .lands-after')).toHaveCount(0);
	await to(box.x + 10, box.y + box.height / 2);
	await page.mouse.up();
	await expect(tabs(page)).toHaveText(['Home', 'Assets', 'Layout', 'Compare']);
	await expect(page.locator('.lands-before, .lands-after')).toHaveCount(0);

	// On the right half of the last tab, after it.
	const last = (await page.getByRole('tab', { name: 'Compare' }).boundingBox())!;
	await page.getByRole('tab', { name: 'Assets' }).dragTo(page.getByRole('tab', { name: 'Compare' }), {
		targetPosition: { x: last.width - 5, y: last.height / 2 }
	});
	await expect(tabs(page)).toHaveText(['Home', 'Layout', 'Compare', 'Assets']);
});

test('a workspace’s icon is chosen from its tab’s menu (e49b)', async ({ page, request }) => {
	await openLayout(page);
	const layout = page.getByRole('tab', { name: 'Layout' });
	await expect(layout.locator('.tb-icon')).toHaveCount(1);

	await layout.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Icon for “Layout”' });
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('rocket');
	await dialog.getByRole('option', { name: /rocket/ }).first().click();
	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect(dialog).toHaveCount(0);
	await expect.poll(async () => (await saved(request)).find((w) => w.name === 'Layout')?.icon).toBe('lucide:rocket');

	await layout.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	await page.getByRole('button', { name: 'No Icon' }).click();
	await page.getByRole('button', { name: 'Done' }).click();
	await expect(layout.locator('.tb-icon')).toHaveCount(0);
});

test('the icon picker offers every icon in tabs, drawn as the grid scrolls (a798)', async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Icon for “Layout”' });
	const tabs = dialog.getByRole('tablist', { name: 'Icon categories' });
	const grid = dialog.getByRole('listbox', { name: 'Icons' });

	// The workspace's icon is in the suggestions, so that tab is open.
	await expect(tabs.getByRole('tab', { name: 'Suggested' })).toHaveAttribute('aria-selected', 'true');
	await tabs.getByRole('tab', { name: 'Stash' }).click();
	const drawn = await grid.getByRole('option').count();
	expect(drawn).toBeLessThan(982);
	await grid.evaluate((el) => (el.scrollTop = el.scrollHeight));
	await expect.poll(() => grid.getByRole('option').count()).toBeGreaterThan(drawn);

	// The search looks in every tab.
	await tabs.getByRole('tab', { name: 'Weather' }).click();
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('airplane duotone');
	await grid.getByRole('option', { name: 'airplane duotone' }).click();
	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect.poll(async () => (await saved(request)).find((w) => w.name === 'Layout')?.icon).toBe('stash:airplane-duotone');
});

test('a run that finishes in another workspace marks its tab until it’s opened (7696)', async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Home' }).click();
	const workflow = await (await request.get('/api/workflows/default-text-basics')).json();
	expect((await (await request.post('/api/run', { data: { workflow } })).json()).ok).toBe(true);

	const layout = page.getByRole('tab', { name: /Layout/ });
	await expect(layout.getByLabel('(finished: “Text Basics”)')).toBeVisible();
	await expect(layout).toHaveAttribute('data-tooltip', /^Finished: “Text Basics”\./);

	await layout.click();
	await page.getByRole('tab', { name: 'Home' }).click();
	await expect(layout.locator('.tb-ended')).toHaveCount(0);
});

test('a maximized area shows Back to Previous and an outline (9ddf)', async ({ page }) => {
	await openLayout(page);
	const areas = page.locator('[data-area-root]');
	await expect(page.locator('[data-area]').first()).toBeVisible();
	const shown = await page.locator('[data-area]').count();
	expect(shown).toBeGreaterThan(1);
	await overCanvas(page);
	await page.keyboard.press('Control+Space');
	await expect(page.locator('[data-area]')).toHaveCount(1);
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toHaveCount(0);
	await expect(areas).toHaveClass(/is-outlined/);

	await page.getByRole('button', { name: 'Back to Previous' }).click();
	await expect(page.locator('[data-area]')).toHaveCount(shown);
	await expect(tabs(page).first()).toBeVisible();
	await expect(areas).not.toHaveClass(/is-outlined/);
});

test('System Notifications folds toasts that repeat into one row (e0f8)', async ({ page }) => {
	const at = Date.now() - 60_000;
	await page.addInitScript((at) => sessionStorage.setItem('jig.toasts', JSON.stringify([
		{ id: 'a', type: 'error', message: 'The engine is away', time: at },
		{ id: 'b', type: 'error', message: 'The engine is away', time: at + 1000 },
		{ id: 'c', type: 'error', message: 'The engine is away', time: at + 2000 },
		{ id: 'd', type: 'info', message: 'Saved “Plans”', time: at + 3000 }
	])), at);
	await openLayout(page);
	await page.getByRole('button', { name: 'System Notifications' }).click();
	const panel = page.getByRole('dialog', { name: 'System Notifications' });
	const notes = panel.locator('.np-note');
	await expect(notes).toHaveCount(2);
	await expect(notes.first()).toContainText('Saved');
	await expect(notes.nth(1)).toContainText('3');
	await notes.nth(1).getByRole('button', { name: 'Show each time' }).click();
	await expect(notes.nth(1).locator('.np-times > div')).toHaveCount(3);
});

test('too many workspaces to fit, only the tabs scroll, by the wheel, between the menus and the project icon', async ({ page }) => {
	await page.setViewportSize({ width: 700, height: 600 });
	await openLayout(page);
	for (let i = 0; i < 4; i++) {
		await page.getByRole('button', { name: 'Add workspace' }).click();
		await page.getByRole('tab', { name: 'Duplicate Current' }).click();
	}
	const strip = page.getByRole('tablist', { name: 'Workspaces' });
	await expect.poll(() => strip.evaluate((e) => e.scrollWidth > e.clientWidth)).toBe(true);
	const file = page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'File', exact: true });
	const projects = page.getByRole('button', { name: 'Project', exact: true });
	const before = { file: (await file.boundingBox())!.x, projects: (await projects.boundingBox())!.x };
	await strip.hover({ position: { x: 20, y: 5 } });
	await page.mouse.wheel(0, 1000);
	await expect.poll(() => strip.evaluate((e) => e.scrollLeft)).toBeGreaterThan(0);
	await expect(page.getByRole('button', { name: 'Add workspace' })).toBeInViewport();
	expect((await file.boundingBox())!.x).toBe(before.file);
	expect((await projects.boundingBox())!.x).toBe(before.projects);
});

test('the status bar’s hints follow a workspace switched by key, the pointer not moved (QA-173)', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	const status = page.getByRole('group', { name: 'Status bar' });
	await expect(status.getByText('Quick Menu')).toBeVisible();
	await page.keyboard.press('Control+PageUp');
	await expect(status.getByText('Quick Menu')).toHaveCount(0);
});

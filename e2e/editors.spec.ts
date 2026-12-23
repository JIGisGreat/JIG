/* Every editor type opens in an area without errors (docs/editors/window/README.md). */

import { expect, openLayout, openSavedAs, overCanvas, test } from './fixtures.ts';

// The Editor Type menu, in its groups' order (`src/lib/app/editor-groups.ts`): Build, AI,
// Organize, Data, Media, System. Chats is no longer offered (E96).
const EDITORS = [
	'Node Editor', 'Layout Editor', 'Widget', 'Dashboard', 'Theme Editor', 'Sites',
	'Chat', 'Agents', 'Skills', 'Prompts',
	'Tasks', 'Task', 'Calendar', 'Event', 'Contacts', 'Contact', 'Mail', 'Automations',
	'Resource Manager', 'File Browser', 'Database', 'Spreadsheet', 'Text Editor', 'Document Viewer',
	'Image Viewer', 'Media Player', 'Video Sequencer', 'Timeline', '3D Viewer',
	'Info', 'Preferences', 'Docs', 'Terminal', 'Containers'
];

test('the editor type menu lists every editor', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	const menu = page.getByRole('menu', { name: 'Editor Type' });
	await expect(menu.getByRole('menuitem')).toHaveText(EDITORS);
	// Every editor at once, in its group's column, with no tabs; the area's own checked.
	await expect(menu.getByRole('group', { name: 'Build' })).toBeVisible();
	await expect(menu.getByRole('group', { name: 'System' })).toBeVisible();
	await expect(menu.getByRole('menuitem', { name: 'Node Editor' }).locator('svg')).toHaveCount(2);
	// Pointed at, an editor says what it's for; typing finds one.
	await menu.getByRole('menuitem', { name: 'Calendar', exact: true }).hover();
	await expect(menu.getByText('Everything dated: events, tasks’ due dates, automations’ runs')).toBeVisible();
	await page.keyboard.type('sheet');
	await page.keyboard.press('Enter');
	await expect(page.getByRole('toolbar', { name: 'Spreadsheet header' }).first()).toBeVisible();
});

for (const editor of EDITORS) {
	test(`opens the ${editor}`, async ({ page }) => {
		await openLayout(page);
		await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
		await page.getByRole('menuitem', { name: editor, exact: true }).click();
		await expect(page.getByRole('toolbar', { name: `${editor} header` }).first()).toBeVisible();
		// Let it load what it shows, so errors from that count too.
		await page.waitForLoadState('networkidle');
	});
}

test('an area saved as Chats, no longer offered, still opens it (E96)', async ({ page, request }) => {
	await openSavedAs(page, request, 'chats');
	const header = page.getByRole('toolbar', { name: 'Chats header' }).first();
	await expect(header).toBeVisible();
	await page.waitForLoadState('networkidle');
	// Its Editor Type menu offers it no more, nor does Add Workspace's.
	await header.getByRole('button', { name: 'Editor type: Chats' }).click();
	const menu = page.getByRole('menu', { name: 'Editor Type' });
	await expect(menu.getByRole('menuitem', { name: 'Chat', exact: true })).toBeVisible();
	await expect(menu.getByRole('menuitem', { name: 'Chats', exact: true })).toHaveCount(0);
});

test('an area saved as the Video Player opens as the Media Player, its id kept (E100)', async ({ page, request }) => {
	await openSavedAs(page, request, 'video');
	const header = page.getByRole('toolbar', { name: 'Media Player header' }).first();
	await expect(header).toBeVisible();
	await page.waitForLoadState('networkidle');
	await header.getByRole('button', { name: 'Editor type: Media Player' }).click();
	const menu = page.getByRole('menu', { name: 'Editor Type' });
	await expect(menu.getByRole('menuitem', { name: 'Media Player', exact: true })).toBeVisible();
	await expect(menu.getByRole('menuitem', { name: 'Video Player' })).toHaveCount(0);
});

test('opens on Home, with its dashboard', async ({ page }) => {
	await page.goto('/');
	await expect(page.getByRole('tab', { name: 'Home' })).toHaveAttribute('aria-selected', 'true');
	// A new install's Home: a note, a chat and the tasks (engine/jig/defaults/dashboards/).
	await expect(page.getByRole('group', { name: 'Chat', exact: true })).toBeVisible();
	await expect(page.getByRole('group', { name: 'Tasks', exact: true })).toBeVisible();
	await page.waitForLoadState('networkidle');
});

test('scrubs a number field by dragging, and types into it on a click (b9f3)', async ({ page }) => {
	// A drag locks the pointer, but Playwright's mouse under a lock moves nonsensically: note
	// that it's asked for, and scrub as without one.
	await page.addInitScript(() => {
		Element.prototype.requestPointerLock = function () {
			document.body.dataset.locked = 'asked';
			return Promise.reject(new Error('not in tests'));
		};
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'System', exact: true }).click();
	await page.getByRole('tablist', { name: 'System tabs' }).getByRole('tab', { name: 'Runs' }).click();
	const field = page.getByRole('slider', { name: 'Times a slow run is passed' });
	await expect(field).toHaveAttribute('aria-valuenow', '3');
	const box = (await field.boundingBox())!;
	await page.mouse.move(box.x + 10, box.y + box.height / 2);
	await page.mouse.down();
	for (let i = 1; i <= 8; i++) await page.mouse.move(box.x + 10 + i * 5, box.y + box.height / 2);
	await page.mouse.up();
	await expect(field).toHaveAttribute('aria-valuenow', '8');
	await expect(page.locator('body')).toHaveAttribute('data-locked', 'asked');
	await field.click();
	await expect(page.getByRole('textbox', { name: 'Times a slow run is passed' })).toBeFocused();
});

test('Start Over is a tab of Defaults, its button under what it does (d348, E82a)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Defaults', exact: true }).click();
	await page.getByRole('tablist', { name: 'Defaults tabs' }).getByRole('tab', { name: 'Start Over' }).click();
	const button = page.getByRole('button', { name: 'Delete Everything…' });
	await expect(button).toBeVisible();
	const description = (await page.getByText(/^Delete everything you've made/).boundingBox())!;
	expect((await button.boundingBox())!.y).toBeGreaterThan(description.y + description.height - 1);
});

test('offers Area once when right-clicking an area (1cb9)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });
	const box = (await header.boundingBox())!;
	// Below the header, where nothing has a menu of its own.
	await page.mouse.click(box.x + box.width - 20, box.y + box.height + 120, { button: 'right' });
	await page.getByRole('menuitem', { name: 'View', exact: true }).hover();
	await expect(page.getByRole('menuitem', { name: 'Sidebar' }).first()).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Area', exact: true })).toHaveCount(1);
});

test("never shows the browser's right-click menu but in a text field (E34)", async ({ page }) => {
	await openLayout(page);
	// Whether the browser would show its menu: the event left alone.
	const browsers = (selector: string, ctrlKey = false) =>
		page.evaluate(
			([s, ctrl]) => {
				const target = s === 'field' ? document.body.appendChild(document.createElement('input')) : document.querySelector(s)!;
				const e = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, ctrlKey: ctrl as boolean });
				target.dispatchEvent(e);
				if (s === 'field') target.remove();
				return !e.defaultPrevented;
			},
			[selector, ctrlKey] as const
		);
	// Where JIG has no menu, outside the areas, and with Ctrl, which JIG leaves to right-drags.
	expect(await browsers('body')).toBe(false);
	expect(await browsers('[data-area]', true)).toBe(false);
	expect(await browsers('field')).toBe(true);
});

test("doesn't save over the layout when it can't load it (B10)", async ({ page, request }) => {
	const before = (await (await request.get('/api/layout')).json()).workspaces.map((w: { id: string }) => w.id);
	let saves = 0;
	await page.route('/api/layout', (route) => {
		if (route.request().method() === 'PUT') saves++;
		return route.request().method() === 'GET' ? route.fulfill({ status: 502 }) : route.continue();
	});
	await page.goto('/');
	// It asks for a few seconds first, in case the engine is restarting.
	await expect(page.getByRole('alert')).toContainText("the layout didn't load", { timeout: 15_000 });
	await page.waitForTimeout(1000);
	expect(saves).toBe(0);
	const after = (await (await request.get('/api/layout')).json()).workspaces.map((w: { id: string }) => w.id);
	expect(after).toEqual(before);

	// Once the engine answers, Retry loads the real one.
	await page.unroute('/api/layout');
	await page.getByRole('button', { name: 'Retry' }).click();
	await expect(page.getByRole('tab', { name: 'Home' })).toBeVisible();
	const shown = (await (await request.get('/api/layout')).json()).workspaces.map((w: { id: string }) => w.id);
	expect(shown).toEqual(before);
});

test('a change undone within the save’s half second stays undone', async ({ page }) => {
	await openLayout(page);
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	const open = await sidebar.count();
	// The layout as opened, saved; then N twice, well inside the half second the save waits.
	await page.waitForTimeout(1000);
	await overCanvas(page);
	await page.keyboard.press('n');
	await page.keyboard.press('n');
	await page.waitForTimeout(1000);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' }).first()).toBeVisible();
	await expect(sidebar).toHaveCount(open);
});

test('a wide board scrolls in its area, the sidebar kept in view (1348)', async ({ page }) => {
	await page.setViewportSize({ width: 1200, height: 800 });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Tasks header' });
	await header.getByText('Board', { exact: true }).click();
	// Eight columns are wider than the area: they scroll, rather than widening the window and
	// pushing the sidebar (open by default) past its edge.
	const close = (await page.getByRole('button', { name: 'Close sidebar (N)' }).boundingBox())!;
	expect(close.x + close.width).toBeLessThanOrEqual(1200);
});

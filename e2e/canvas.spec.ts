/* Canvas workspaces (docs/editors/window/canvases.md): a tiled workspace turned into a
   window on a plane, zoomed and panned, with the editors in it still under the pointer. */

import { expect, openLayout, test, putLayout } from './fixtures.ts';
import type { Page } from '@playwright/test';

const theWindow = (page: Page) => page.locator('[data-canvas-window]');
const bar = (page: Page, i: number) => theWindow(page).nth(i).getByRole('toolbar', { name: 'Window' });

/** Waits for a zoom or pan to settle, when the editors redraw at it. */
const settled = (page: Page) => page.waitForTimeout(400);

async function convert(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect(theWindow(page)).toHaveCount(1);
}

test('Convert to Canvas makes the layout one window, with plane round it (ca3f)', async ({ page, request }) => {
	await convert(page);
	await expect(page.locator('[data-canvas-window] [data-area]')).toHaveCount(2);
	// At 100%: the window as wide as it's kept.
	const kept = async () => (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas?.windows[0]?.w;
	await expect.poll(kept).toBeDefined();
	expect(Math.abs((await theWindow(page).boundingBox())!.width - (await kept()))).toBeLessThan(1);
	// The plane less a margin all round, so it's seen to be a window: about 100 pixels, as the
	// plane's size is reckoned before it's drawn.
	const win = (await theWindow(page).boundingBox())!;
	const plane = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	expect(Math.abs(win.x - plane.x - 100)).toBeLessThan(6);
	expect(Math.abs(plane.x + plane.width - win.x - win.width - 100)).toBeLessThan(6);
	expect(Math.abs(plane.y + plane.height - win.y - win.height - 100)).toBeLessThan(6);
	// Its title bar is above it, in view: its buttons can be clicked.
	await bar(page, 0).getByRole('button', { name: 'Maximize' }).click();
	await bar(page, 0).getByRole('button', { name: 'Back', exact: true }).click();
	// Double-clicking its title renames it, though a press there starts a move.
	await bar(page, 0).locator('.board-card-title').dblclick();
	await page.getByRole('textbox', { name: 'Window name' }).fill('Main');
	await page.keyboard.press('Enter');
	await expect(bar(page, 0).locator('.board-card-title')).toHaveText('Main');
	// Kept with the layout, and not offered again.
	await expect.poll(async () => {
		const ws = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		return ws && !ws.root && ws.canvas?.windows.length;
	}).toBe(1);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Convert to Canvas' })).toBeDisabled();
});

test('Ctrl and the wheel zoom toward the pointer, Space and a drag pan, and Zoom to Fit frames (ca3f)', async ({ page }) => {
	await convert(page);
	const before = (await theWindow(page).boundingBox())!;
	const at = { x: before.x + 200, y: before.y + 150 };
	await page.mouse.move(at.x, at.y);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, 350);
	await page.keyboard.up('Control');
	await expect.poll(async () => (await theWindow(page).boundingBox())!.width).toBeLessThan(before.width * 0.99);
	const after = (await theWindow(page).boundingBox())!;
	const k = after.width / before.width;
	expect(k).toBeLessThan(0.8);
	// The point under the pointer stays there.
	expect(Math.abs(after.x + (at.x - before.x) * k - at.x)).toBeLessThan(2);
	expect(Math.abs(after.y + (at.y - before.y) * k - at.y)).toBeLessThan(2);

	// Space and a drag pan, over a window too.
	await page.mouse.move(after.x + 50, after.y + 60);
	await page.keyboard.down(' ');
	await page.mouse.down();
	await page.mouse.move(after.x + 110, after.y + 100, { steps: 4 });
	await page.mouse.up();
	await page.keyboard.up(' ');
	const panned = (await theWindow(page).boundingBox())!;
	expect(Math.round(panned.x - after.x)).toBe(60);
	expect(Math.round(panned.y - after.y)).toBe(40);

	// The empty plane's menu: Zoom to Fit centres the window at 100% at most.
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	await page.mouse.click(main.x + 8, main.y + main.height - 8, { button: 'right' });
	await page.getByRole('menuitem', { name: 'Zoom to Fit' }).click();
	const fit = (await theWindow(page).boundingBox())!;
	expect(Math.abs(fit.x + fit.width / 2 - (main.x + main.width / 2))).toBeLessThan(2);
	expect(fit.width).toBeLessThan(main.width);
});

test('a node in a zoomed window stays under the pointer as it is dragged (ca3f)', async ({ page }) => {
	await convert(page);
	const node = page.locator('.svelte-flow__node').first();
	await expect(node).toBeVisible();
	const win = (await theWindow(page).boundingBox())!;
	await page.mouse.move(win.x + win.width / 2, win.y + win.height / 2);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, 200);
	await page.keyboard.up('Control');
	await settled(page);

	// Once the drag has started, the node moves as far as the pointer does.
	const start = (await node.boundingBox())!;
	const from = { x: start.x + start.width / 2, y: start.y + 8 };
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	await page.mouse.move(from.x + 20, from.y + 10, { steps: 4 });
	const box = (await node.boundingBox())!;
	await page.mouse.move(from.x + 100, from.y + 50, { steps: 8 });
	const moved = (await node.boundingBox())!;
	await page.mouse.up();
	expect(Math.abs(moved.x - box.x - 80)).toBeLessThan(3);
	expect(Math.abs(moved.y - box.y - 40)).toBeLessThan(3);
});

test('Add Workspace › Canvas makes an empty canvas with its toolbar open (c858)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Add workspace' }).click();
	await page.getByRole('tab', { name: 'Canvas', exact: true }).click();
	await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('application', { name: 'Canvas' })).toBeVisible();
	await expect(theWindow(page)).toHaveCount(0);
	// Its toolbar is open, to add from: a note in the middle of the view.
	const toolbar = page.getByRole('complementary', { name: 'Toolbar' });
	await expect(toolbar.getByRole('toolbar', { name: 'Annotate' })).toBeVisible();
	await toolbar.getByRole('button', { name: 'Note', exact: true }).click();
	await expect(page.locator('[data-canvas-note]')).toHaveCount(1);
});

/** Converts, then zooms out to leave empty plane around the window. */
async function convertAndZoomOut(page: Page): Promise<void> {
	await convert(page);
	// The plane alone, its toolbar closed, for room to add and resize windows in.
	await page.getByRole('toolbar', { name: 'Canvas header' }).getByRole('button', { name: 'Toolbar', exact: true }).click();
	const win = (await theWindow(page).boundingBox())!;
	await page.mouse.move(win.x + win.width / 2, win.y + win.height / 2);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, 500);
	await page.keyboard.up('Control');
	await settled(page);
}

/** Add › Editor › an editor's window, centred where the plane was right-clicked. */
async function addWindow(page: Page, at: { x: number; y: number }, editor: string): Promise<void> {
	await page.mouse.click(at.x, at.y, { button: 'right' });
	await page.getByRole('menuitem', { name: /^Add/ }).hover();
	await page.getByRole('menuitem', { name: 'Editor', exact: true }).hover();
	await page.getByRole('menuitem', { name: editor, exact: true }).click();
}

async function drag(page: Page, from: { x: number; y: number }, by: { x: number; y: number }): Promise<void> {
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	await page.mouse.move(from.x + by.x, from.y + by.y, { steps: 6 });
	await page.mouse.up();
}

test('windows are added where the pointer is, moved by their bars, lined up and resized (ca3f)', async ({ page, request }) => {
	await convertAndZoomOut(page);
	const first = (await theWindow(page).boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	const empty = { x: first.x + first.width + 120, y: main.y + main.height / 2 };
	// A press on the empty plane closes the Add menu, though the plane takes it for a box (9bb1).
	await page.mouse.move(empty.x, empty.y);
	await page.keyboard.press('Shift+A');
	await expect(page.getByRole('menu', { name: 'Add' })).toBeVisible();
	await page.mouse.click(empty.x - 60, empty.y - 60);
	await expect(page.getByRole('menu')).toHaveCount(0);
	await addWindow(page, empty, 'Calendar');
	await expect(theWindow(page)).toHaveCount(2);
	const added = theWindow(page).filter({ has: page.getByRole('toolbar', { name: 'Calendar header' }) });
	await expect(added).toBeVisible();

	// Moved by its bar to 3 pixels below the first's top, it lines up with it.
	const box = (await added.boundingBox())!;
	const grip = (await added.getByRole('toolbar', { name: 'Window' }).boundingBox())!;
	await drag(page, { x: grip.x + 30, y: grip.y + grip.height / 2 }, { x: 0, y: first.y + 3 - box.y });
	await expect.poll(async () => Math.round((await added.boundingBox())!.y - first.y)).toBe(0);

	// Its lower right corner resizes it.
	const before = (await added.boundingBox())!;
	await drag(page, { x: before.x + before.width + 2, y: before.y + before.height + 2 }, { x: 60, y: 40 });
	const after = (await added.boundingBox())!;
	expect(Math.round(after.width - before.width)).toBe(60);
	expect(Math.round(after.height - before.height)).toBe(40);
	expect(Math.round(after.x - before.x)).toBe(0);

	// Esc during a resize puts it back as it was, adding nothing to it (12b0).
	await page.mouse.move(after.x + after.width + 2, after.y + after.height + 2);
	await page.mouse.down();
	await page.mouse.move(after.x + after.width + 80, after.y + after.height + 60, { steps: 4 });
	await page.keyboard.press('Escape');
	await page.mouse.up();
	const back = (await added.boundingBox())!;
	expect(Math.round(back.width - after.width)).toBe(0);
	// Saved once the layout settles, half a second after it stops changing.
	await expect.poll(async () => {
		const ws = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		const wins: object[] = ws?.canvas?.windows ?? [];
		return { windows: wins.length, sized: wins.some((w) => 'size' in w) };
	}).toEqual({ windows: 2, sized: false });
});

test('a box selects windows and they move together; Maximize fills the view and Close removes one (ca3f)', async ({ page, request }) => {
	await convertAndZoomOut(page);
	const first = (await theWindow(page).boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	await addWindow(page, { x: first.x + first.width + 120, y: main.y + main.height / 2 }, 'Calendar');
	await expect(theWindow(page)).toHaveCount(2);

	// A box from the plane's empty corner, under its header, over both.
	const room = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	await drag(page, { x: room.x + 4, y: room.y + 4 }, { x: room.width - 60, y: room.height - 60 });
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(2);
	const a = (await theWindow(page).nth(0).boundingBox())!;
	const b = (await theWindow(page).nth(1).boundingBox())!;
	const grip = (await bar(page, 0).boundingBox())!;
	await drag(page, { x: grip.x + 30, y: grip.y + grip.height / 2 }, { x: 25, y: 15 });
	for (const [i, was] of [a, b].entries()) {
		const now = (await theWindow(page).nth(i).boundingBox())!;
		expect(Math.round(now.x - was.x)).toBe(25);
		expect(Math.round(now.y - was.y)).toBe(15);
	}
	await page.mouse.move(main.x + 4, main.y + main.height - 4);
	await page.keyboard.press('Escape');
	await expect(page.locator('[data-canvas-window].is-selected')).toHaveCount(0);

	// Maximize fills the view at 100%; Back returns.
	const calendar = theWindow(page).filter({ has: page.getByRole('toolbar', { name: 'Calendar header' }) });
	await calendar.getByRole('button', { name: 'Maximize' }).click();
	const full = (await calendar.boundingBox())!;
	const plane = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	expect(Math.abs(full.width - plane.width)).toBeLessThan(2);
	// The plane is out of sight, so the header's Add and Select can't act on it.
	const header = page.getByRole('toolbar', { name: 'Canvas header' });
	await expect(header.getByRole('button', { name: 'Add', exact: true })).toBeDisabled();
	await expect(header.getByRole('button', { name: 'Select', exact: true })).toBeDisabled();
	// Back is the editors' own: solid, at the start of the bar (298b).
	const winBar = calendar.getByRole('toolbar', { name: 'Window' });
	const back = winBar.getByRole('button', { name: 'Back', exact: true });
	expect((await back.boundingBox())!.x).toBeLessThan((await winBar.getByText('Calendar', { exact: true }).boundingBox())!.x);
	expect(await back.evaluate((el) => getComputedStyle(el).backgroundColor)).not.toBe('rgba(0, 0, 0, 0)');
	await back.click();
	expect((await calendar.boundingBox())!.width).toBeLessThan(main.width / 2);

	// Close, kept with the layout.
	await calendar.getByRole('button', { name: 'Close' }).click();
	await expect(theWindow(page)).toHaveCount(1);
	await expect.poll(async () => {
		const ws = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		return ws?.canvas?.windows.length;
	}).toBe(1);
	// The last window closes too, leaving the plane empty, kept with the layout (c858).
	await bar(page, 0).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Close Window' }).click();
	await expect(theWindow(page)).toHaveCount(0);
	await expect.poll(async () => {
		const ws = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		return ws?.canvas?.windows.length;
	}).toBe(0);
});

test('on a canvas, what the workspace has no editor for opens in a new window (ca3f)', async ({ page }) => {
	const socket = page.waitForEvent('websocket', (ws) => ws.url().includes('/api/events'));
	await convert(page);
	const client = new URL((await socket).url()).searchParams.get('client') ?? '';
	const status = await page.evaluate(
		async (client) => (await fetch('/api/show', { method: 'POST', headers: { 'content-type': 'application/json', 'x-jig-client': client }, body: JSON.stringify({ what: 'agent:assistant' }) })).status,
		client
	);
	expect(status).toBe(200);
	await expect(theWindow(page)).toHaveCount(2);
	const agents = theWindow(page).filter({ has: page.getByRole('toolbar', { name: 'Agents header' }) });
	await expect(agents).toBeVisible();
	// Nothing was swapped, so there's no Back; and the view went to the new window.
	await expect(agents.getByRole('toolbar', { name: 'Agents header' }).getByRole('button', { name: 'Back' })).toHaveCount(0);
	const box = (await agents.boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	expect(box.x).toBeGreaterThanOrEqual(main.x - 1);
	expect(box.x + box.width).toBeLessThanOrEqual(main.x + main.width + 1);
});

test('an area dragged out of a window onto the plane becomes a window of its own (97c5)', async ({ page }) => {
	await convertAndZoomOut(page);
	const win = (await theWindow(page).boundingBox())!;
	const info = page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: 'Info header' }) });
	// Inside the corner's triangle, small at this zoom.
	const corner = (await info.locator('.area-corner--tr').boundingBox())!;
	const from = { x: corner.x + corner.width * 0.8, y: corner.y + corner.height * 0.2 };
	await drag(page, from, { x: win.x + win.width + 80 - from.x, y: 0 });
	await expect(theWindow(page)).toHaveCount(2);
	const out = theWindow(page).filter({ has: page.getByRole('toolbar', { name: 'Info header' }) });
	await expect(out.locator('[data-area]')).toHaveCount(1);
	// The corner dragged from is where it was let go, and the node editor has the first window.
	const box = (await out.boundingBox())!;
	expect(Math.abs(box.x + box.width - (win.x + win.width + 80))).toBeLessThan(4);
	const first = theWindow(page).filter({ hasNot: page.getByRole('toolbar', { name: 'Info header' }) });
	await expect(first.locator('[data-area]')).toHaveCount(1);
});

test('a window moved onto another’s edge joins it, side by side (97c5)', async ({ page, request }) => {
	await convertAndZoomOut(page);
	const first = (await theWindow(page).boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	await addWindow(page, { x: first.x + first.width + 120, y: main.y + main.height / 2 }, 'Calendar');
	await expect(theWindow(page)).toHaveCount(2);
	const added = theWindow(page).filter({ has: page.getByRole('toolbar', { name: 'Calendar header' }) });
	const width = (await added.boundingBox())!.width;
	const grip = (await added.getByRole('toolbar', { name: 'Window' }).boundingBox())!;
	const from = { x: grip.x + 30, y: grip.y + grip.height / 2 };
	// The pointer just inside the first's right edge, kept there a moment.
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	await page.mouse.move(first.x + first.width - 8, first.y + first.height / 2, { steps: 6 });
	await expect(page.locator('.cw-dock')).toHaveCount(2);
	await page.mouse.up();
	await expect(theWindow(page)).toHaveCount(1);
	await expect(theWindow(page).locator('[data-area]')).toHaveCount(3);
	const joined = (await theWindow(page).boundingBox())!;
	expect(Math.abs(joined.x - first.x)).toBeLessThan(2);
	expect(Math.abs(joined.width - (first.width + width))).toBeLessThan(3);
	const calendar = (await page.getByRole('toolbar', { name: 'Calendar header' }).boundingBox())!;
	expect(calendar.x).toBeGreaterThan(first.x + first.width - 3);
	await expect.poll(async () => {
		const ws = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		return ws?.canvas?.windows.length;
	}).toBe(1);
});

test('Add › Workspace places a tiled layout on the canvas as a window (97c5)', async ({ page }) => {
	await convertAndZoomOut(page);
	const first = (await theWindow(page).boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	await page.mouse.click(first.x + first.width + 100, main.y + main.height / 2, { button: 'right' });
	await page.getByRole('menuitem', { name: /^Add/ }).hover();
	await page.getByRole('menuitem', { name: 'Workspace', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'Compare', exact: true }).click();
	await expect(theWindow(page)).toHaveCount(2);
	const placed = theWindow(page).filter({ has: page.getByRole('toolbar', { name: 'Window' }).getByText('Compare', { exact: true }) });
	await expect(placed).toHaveCount(1);
	expect(await placed.locator('[data-area]').count()).toBeGreaterThan(1);
});

test('a canvas area a layout puts in a tiled workspace is read as a Node Editor (B88)', async ({ page, request }) => {
	await page.goto('/');
	const layout = await (await request.get('/api/layout')).json();
	const ws = layout.workspaces.find((w: { name: string }) => w.name === 'Layout');
	ws.root = { kind: 'area', id: 'astray', type: 'canvas', spaces: {}, back: [{ type: 'canvas', space: null, label: 'Canvas' }] };
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' })).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('button', { name: 'Back', exact: true })).toHaveCount(0);
	// Kept so once the layout saves again.
	await expect.poll(async () => {
		const now = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
		return [now.root.type, now.root.back?.length ?? 0];
	}).toEqual(['node', 0]);
});

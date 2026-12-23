/* Notes on a canvas (docs/editors/window/canvas-items.md#notes-on-a-canvas): Miro's stickies,
   Markdown on a coloured card in one stack with the windows, written in place, moved with the
   windows, and undone. */

import { expect, openLayout, test, putLayout } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const theWindow = (page: Page) => page.locator('[data-canvas-window]');
const notes = (page: Page) => page.locator('[data-canvas-note]');

async function convert(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect(theWindow(page)).toHaveCount(1);
	// Zoomed out, so there's empty plane beside the window.
	const win = (await theWindow(page).boundingBox())!;
	await page.mouse.move(win.x + win.width / 2, win.y + win.height / 2);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, 500);
	await page.keyboard.up('Control');
	await page.waitForTimeout(400);
}

/** A point of the empty plane, right of the window. */
async function beside(page: Page): Promise<{ x: number; y: number }> {
	const win = (await theWindow(page).boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	return { x: (win.x + win.width + main.x + main.width) / 2, y: main.y + main.height / 2 };
}

const saved = async (request: APIRequestContext) =>
	(await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas?.notes ?? [];

test('Shift+N writes a note where the pointer is, shown as Markdown and kept with the layout (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	await page.mouse.move(at.x, at.y);
	await page.keyboard.press('Shift+N');
	const field = page.getByRole('textbox', { name: 'Note text' });
	await expect(field).toBeFocused();
	await page.keyboard.type('**Ideas**\n\n- one');
	await page.keyboard.press('Escape');
	await expect(notes(page).locator('strong')).toHaveText('Ideas');
	await expect(notes(page).getByRole('listitem')).toHaveText('one');
	const box = (await notes(page).boundingBox())!;
	expect(Math.abs(box.x + box.width / 2 - at.x)).toBeLessThan(3);
	await expect.poll(async () => (await saved(request))[0]?.text).toBe('**Ideas**\n\n- one');

	// A double-click writes in it again.
	await notes(page).dblclick();
	await expect(field).toHaveValue('**Ideas**\n\n- one');
	await expect(field).toBeFocused();
	await page.keyboard.type('!');
	await page.keyboard.press('Escape');
	await expect(field).toHaveCount(0);
	await expect(notes(page).locator('strong')).toHaveText('Ideas');
	await expect(notes(page).getByRole('listitem')).toHaveText('one!');
});

test('a note is moved and coloured, deleted with Delete and brought back by undo (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	await page.mouse.click(at.x, at.y, { button: 'right' });
	await page.getByRole('menuitem', { name: /^Add/ }).hover();
	await page.getByRole('menuitem', { name: /^Note/ }).click();
	await page.keyboard.type('Remember');
	await page.mouse.click(at.x, at.y + 200);
	await expect(notes(page)).toHaveText('Remember');

	// Dragged anywhere on it, it moves.
	const before = (await notes(page).boundingBox())!;
	await page.mouse.move(before.x + 20, before.y + 20);
	await page.mouse.down();
	await page.mouse.move(before.x + 60, before.y + 50, { steps: 6 });
	await page.mouse.up();
	const after = (await notes(page).boundingBox())!;
	expect(Math.round(after.x - before.x)).toBe(40);
	expect(Math.round(after.y - before.y)).toBe(30);

	// Its right-click colours it.
	await notes(page).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Colour' }).hover();
	await page.getByRole('menuitem', { name: 'Blue' }).click();
	await expect.poll(async () => (await saved(request))[0]?.colour).toBe('blue');

	// Selected, Delete over the plane removes it, and undo brings it back.
	await notes(page).click();
	await page.mouse.move(at.x, at.y + 200);
	await page.keyboard.press('Delete');
	await expect(notes(page)).toHaveCount(0);
	await page.keyboard.press('Control+z');
	await expect(notes(page)).toHaveText('Remember');
	await expect.poll(async () => (await saved(request)).length).toBe(1);
});

test('Shift+T writes a text as wide as its words, sized from its menu, and an empty one goes (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	await page.mouse.move(at.x, at.y);
	await page.keyboard.press('Shift+T');
	const field = page.getByRole('textbox', { name: 'Text' });
	await expect(field).toBeFocused();
	await page.keyboard.press('Escape');
	// Left empty, it's never added.
	await expect(notes(page)).toHaveCount(0);
	await expect.poll(async () => (await saved(request)).length).toBe(0);

	await page.mouse.move(at.x, at.y);
	await page.keyboard.press('Shift+T');
	await page.keyboard.type('Title');
	await page.keyboard.press('Escape');
	await expect(notes(page)).toHaveText('Title');
	await expect.poll(async () => (await saved(request))[0]?.kind).toBe('text');
	const small = (await notes(page).boundingBox())!;

	// Size › Huge makes its words, and it, larger; Default is its colour until given one.
	await notes(page).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Colour' }).hover();
	await expect(page.getByRole('menuitem', { name: 'Default' })).toBeVisible();
	await page.getByRole('menuitem', { name: 'Size' }).hover();
	await page.getByRole('menuitem', { name: 'Huge' }).click();
	await expect.poll(async () => (await notes(page).boundingBox())!.width).toBeGreaterThan(small.width * 3);
	await expect.poll(async () => (await saved(request))[0]?.size).toBe(144);

	// Undo puts its size back; emptied, it's deleted.
	await page.mouse.move(at.x, at.y + 250);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await notes(page).boundingBox())!.width).toBeLessThan(small.width * 1.5);
	await notes(page).dblclick();
	await page.keyboard.press('Control+a');
	await page.keyboard.press('Backspace');
	await page.keyboard.press('Escape');
	await expect(notes(page)).toHaveCount(0);
});

test('a canvas with notes and no windows, as an import can bring, is drawn and fitted (12b0)', async ({ page, request }) => {
	await convert(page);
	const layoutCanvas = (l: { workspaces: { name: string; canvas?: Record<string, unknown> }[] }) => l.workspaces.find((w) => w.name === 'Layout')?.canvas;
	await expect.poll(async () => !!layoutCanvas(await (await request.get('/api/layout')).json())).toBe(true);
	const layout = await (await request.get('/api/layout')).json();
	const canvas = layoutCanvas(layout)!;
	canvas.windows = [];
	canvas.maximized = null;
	canvas.notes = [{ id: 'cnonly', x: 3000, y: 2000, w: 200, h: 160, text: 'Alone here' }];
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(theWindow(page)).toHaveCount(0);
	await page.getByRole('toolbar', { name: 'Canvas view controls' }).getByRole('button', { name: 'Zoom to Fit' }).click();
	await expect(notes(page).filter({ hasText: 'Alone here' })).toBeInViewport();
});

test('windows and notes are one stack, ordered from the right-click and the keys, undone (4ab0)', async ({ page, request }) => {
	await convert(page);
	const z = async (l: ReturnType<Page['locator']>) => Number(await l.evaluate((el) => getComputedStyle(el).zIndex));
	const order = async () => (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas?.order;
	const at = await beside(page);
	await page.mouse.move(at.x, at.y);
	await page.keyboard.press('Shift+N');
	await page.keyboard.type('On top');
	await page.keyboard.press('Escape');
	// Made last, it's in front of the window; the window used comes in front of it.
	expect(await z(notes(page))).toBeGreaterThan(await z(theWindow(page)));
	const bar = theWindow(page).getByRole('toolbar', { name: 'Window' });
	await bar.click();
	expect(await z(theWindow(page))).toBeGreaterThan(await z(notes(page)));

	// Order › Bring to Front on the note's right-click, an undo step.
	await notes(page).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Order' }).hover();
	await page.getByRole('menuitem', { name: 'Bring to Front' }).click();
	expect(await z(notes(page))).toBeGreaterThan(await z(theWindow(page)));
	await expect.poll(order).toEqual([await theWindow(page).getAttribute('data-canvas-window'), await notes(page).getAttribute('data-canvas-note')]);
	await page.mouse.move(at.x, at.y + 200);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await z(theWindow(page))) > (await z(notes(page)))).toBe(true);

	// Selected, Ctrl+] over the plane brings it forward, past the window.
	await notes(page).click();
	await page.mouse.move(at.x, at.y + 200);
	await page.keyboard.press('Control+BracketRight');
	expect(await z(notes(page))).toBeGreaterThan(await z(theWindow(page)));
	await page.keyboard.press('Control+Shift+BracketLeft');
	expect(await z(theWindow(page))).toBeGreaterThan(await z(notes(page)));
});

test('Align › lines up the selected windows and notes, one undo step (2ab6)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	for (const [dx, dy] of [[0, -80], [40, 60]]) {
		await page.mouse.move(at.x + dx, at.y + dy);
		await page.keyboard.press('Shift+N');
		await page.keyboard.type('Note');
		await page.keyboard.press('Escape');
	}
	const tops = async () => {
		const c = (await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas;
		return [...(c?.windows ?? []), ...(c?.notes ?? [])].map((x: { y: number }) => x.y);
	};
	await expect.poll(async () => new Set(await tops()).size).toBe(3);
	const before = await tops();
	await page.mouse.move(at.x, at.y + 200);
	await page.keyboard.press('a');
	await notes(page).first().click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Align' }).hover();
	await page.getByRole('menuitem', { name: 'Align Top' }).click();
	await expect.poll(tops).toEqual(before.map(() => Math.min(...before)));
	await page.mouse.move(at.x, at.y + 200);
	await page.keyboard.press('Control+z');
	await expect.poll(tops).toEqual(before);
});

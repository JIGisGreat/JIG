/* Frames on a canvas (docs/editors/window/canvas-items.md#frames-on-a-canvas): a named box that
   keeps what's put in it, as the Node Editor's, fitting round it and moving it, and a bookmark gone
   to from View and the sidebar (30f2). */

import { expect, openLayout, test } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const theWindow = (page: Page) => page.locator('[data-canvas-window]');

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

type Box = { id: string; x: number; y: number; w: number; h: number; frame?: string };
type Note = Box & { text: string; kind?: string };

const layoutCanvas = async (request: APIRequestContext) =>
	(await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas;
const saved = async (request: APIRequestContext): Promise<Note[]> => (await layoutCanvas(request))?.notes ?? [];
const savedWindow = async (request: APIRequestContext): Promise<Box> => (await layoutCanvas(request)).windows[0];

test('Ctrl+J puts the selected in a frame that fits and moves them, Alt+P takes one out, and View and the sidebar go to it (30f2)', async ({ page, request }) => {
	await convert(page);
	const win = (await theWindow(page).boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	const at = { x: (win.x + win.width + main.x + main.width) / 2, y: main.y + main.height / 2 };
	await page.mouse.move(at.x, at.y);
	await page.keyboard.press('Shift+N');
	await page.keyboard.type('Inside');
	await page.keyboard.press('Escape');

	// The note is selected, and Shift and a click on the window's bar adds it: Ctrl+J puts both
	// in a frame, fitted round them, named as it's made.
	const bar = (await theWindow(page).getByRole('toolbar', { name: 'Window' }).boundingBox())!;
	await page.keyboard.down('Shift');
	await page.mouse.click(bar.x + 40, bar.y + bar.height / 2);
	await page.keyboard.up('Shift');
	await page.mouse.move(at.x, main.y + 20);
	await page.keyboard.press('Control+j');
	await page.getByRole('textbox', { name: 'Frame name' }).fill('Inputs');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await saved(request)).find((n) => n.kind === 'frame')?.text).toBe('Inputs');
	const all = await saved(request);
	const note = all.find((n) => n.text === 'Inside')!;
	const frame = all.find((n) => n.kind === 'frame')!;
	const placed = await savedWindow(request);
	expect([note.frame, placed.frame]).toEqual([frame.id, frame.id]);
	expect([frame.x, frame.y]).toEqual([Math.min(note.x, placed.x) - 48, Math.min(note.y, placed.y) - 48]);
	expect(frame.x + frame.w).toBe(Math.max(note.x + note.w, placed.x + placed.w) + 48);

	// A drag on its name moves what's in it, the window too, and Ctrl+Z puts them all back.
	const name = page.getByRole('button', { name: 'Inputs' });
	const n = (await name.boundingBox())!;
	await page.mouse.move(n.x + 4, n.y + n.height / 2);
	await page.mouse.down();
	await page.mouse.move(n.x + 40, n.y + n.height / 2 + 30, { steps: 5 });
	await page.mouse.up();
	await expect.poll(async () => (await saved(request)).find((x) => x.kind === 'frame')!.x).not.toBe(frame.x);
	const moved = await saved(request);
	const f2 = moved.find((x) => x.kind === 'frame')!;
	const n2 = moved.find((x) => x.text === 'Inside')!;
	const w2 = await savedWindow(request);
	expect([n2.x - note.x, n2.y - note.y]).toEqual([f2.x - frame.x, f2.y - frame.y]);
	expect([w2.x - placed.x, w2.y - placed.y]).toEqual([f2.x - frame.x, f2.y - frame.y]);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => [(await savedWindow(request)).x, (await saved(request)).find((x) => x.kind === 'frame')!.x]).toEqual([placed.x, frame.x]);

	// Alt+P takes the note out, and the frame fits the window alone.
	await page.getByRole('note', { name: 'Note' }).click();
	await page.keyboard.press('Alt+p');
	await expect.poll(async () => (await saved(request)).find((x) => x.text === 'Inside')!.frame).toBeUndefined();
	await expect.poll(async () => (await saved(request)).find((x) => x.kind === 'frame')!.x).toBe(placed.x - 48);

	// View › Go to Frame selects it.
	await page.mouse.move(at.x, main.y + 20);
	await page.keyboard.press('Alt+a');
	await expect(page.locator('.cf.is-selected')).toHaveCount(0);
	const header = page.getByRole('toolbar', { name: 'Canvas header' });
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Go to Frame' }).hover();
	await page.getByRole('menuitem', { name: 'Inputs' }).click();
	await expect(page.locator('.cf.is-selected')).toHaveCount(1);

	// The sidebar's View tab lists it.
	await page.mouse.move(at.x, main.y + 20);
	await page.keyboard.press('Alt+a');
	await header.getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Canvas sidebar' });
	await sidebar.getByText('Inputs').click();
	await expect(page.locator('.cf.is-selected')).toHaveCount(1);
});

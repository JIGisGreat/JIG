/* Annotations on a canvas (docs/editors/annotations.md): Blender's Annotate tool and keys on the
   plane, each stroke an undo step, the eraser cutting what it crosses. */

import { expect, openLayout, test } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const theWindow = (page: Page) => page.locator('[data-canvas-window]');
const drawn = (page: Page) => page.locator('svg.sl polyline');
/** The plane's tools, not those of a node editor's toolbar in a window. */
const tools = (page: Page) => page.getByRole('complementary', { name: 'Canvas toolbar' }).getByRole('toolbar', { name: 'Annotate' });
const tool = (page: Page, name: string) => tools(page).getByRole('button', { name, exact: true });

async function convert(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect(theWindow(page)).toHaveCount(1);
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

type Saved = { id: string; points: number[]; colour?: string; thickness?: number };

const strokes = async (request: APIRequestContext): Promise<Saved[]> =>
	(await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas?.strokes ?? [];

async function drag(page: Page, from: { x: number; y: number }, dx: number, dy: number, button: 'left' | 'right' = 'left') {
	await page.mouse.move(from.x, from.y);
	await page.mouse.down({ button });
	await page.mouse.move(from.x + dx / 2, from.y + dy / 2 + 20, { steps: 8 });
	await page.mouse.move(from.x + dx, from.y + dy, { steps: 8 });
	await page.mouse.up({ button });
}

test('the Annotate tool draws a freehand stroke on the plane, undone and redone as a step (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	await tool(page, 'Annotate').click();
	// The pen's settings show while an annotate tool is chosen.
	await expect(tools(page).getByRole('button', { name: 'Colour' })).toBeVisible();
	await drag(page, { x: at.x - 60, y: at.y }, 120, 0);
	await expect(drawn(page)).toHaveCount(1);
	await expect.poll(async () => (await strokes(request)).length).toBe(1);
	const s = (await strokes(request))[0];
	// Smoothed and thinned: far fewer points than the pointer gave.
	expect(s.points.length).toBeGreaterThanOrEqual(4);
	expect(s.points.length).toBeLessThan(32);

	// Over a window, a drag is the window's.
	const win = (await theWindow(page).boundingBox())!;
	await drag(page, { x: win.x + win.width / 2, y: win.y + win.height / 2 }, 60, 0);
	await expect(drawn(page)).toHaveCount(1);

	await page.mouse.move(at.x, at.y + 150);
	await page.keyboard.press('Control+z');
	await expect(drawn(page)).toHaveCount(0);
	await expect.poll(async () => (await strokes(request)).length).toBe(0);
	await page.keyboard.press('Control+Shift+z');
	await expect(drawn(page)).toHaveCount(1);
});

test('D draws with the Select tool, Alt+D a line, and D and a right-drag erases what it crosses (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	await page.mouse.move(at.x, at.y);
	await page.keyboard.down('d');
	await drag(page, { x: at.x - 80, y: at.y - 60 }, 160, 0);
	await page.keyboard.down('Alt');
	await page.mouse.move(at.x - 80, at.y + 60);
	await page.mouse.down();
	await page.mouse.move(at.x + 80, at.y + 60, { steps: 6 });
	await page.mouse.up();
	await page.keyboard.up('Alt');
	await expect.poll(async () => (await strokes(request)).length).toBe(2);
	const line = (await strokes(request))[1];
	expect(line.points.length).toBe(4);

	// A right-drag across the line's middle cuts it in two, and the menu doesn't open.
	await page.mouse.move(at.x, at.y + 30);
	await page.mouse.down({ button: 'right' });
	await page.mouse.move(at.x, at.y + 90, { steps: 6 });
	await page.mouse.up({ button: 'right' });
	await page.keyboard.up('d');
	await expect(page.getByRole('menu')).toHaveCount(0);
	await expect.poll(async () => (await strokes(request)).length).toBe(3);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await strokes(request)).length).toBe(2);
});

test('a polygon is a click at each point until Enter, and Delete Annotations clears them (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	await tool(page, 'Annotate Polygon').click();
	await page.mouse.click(at.x - 60, at.y);
	await page.mouse.click(at.x, at.y - 60);
	await page.mouse.click(at.x + 60, at.y);
	await page.mouse.move(at.x, at.y + 60);
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await strokes(request))[0]?.points.length).toBe(6);

	// Back to Select, the plane's right-click deletes every stroke.
	await tool(page, 'Select').click();
	await page.mouse.click(at.x, at.y + 120, { button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Annotations' }).click();
	await expect(drawn(page)).toHaveCount(0);
	await expect.poll(async () => (await strokes(request)).length).toBe(0);
});

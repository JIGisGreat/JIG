/* A large canvas (docs/editors/window/canvases.md#getting-around-a-large-canvas): windows out of
   view aren't drawn, zoomed far out they're outlines, the minimap pans, and the command palette
   goes to a window. */

import { expect, openLayout, test, putLayout } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const theWindow = (page: Page) => page.locator('[data-canvas-window]');
const faraway = (page: Page) => theWindow(page).filter({ hasText: 'Faraway' });

type Layout = { workspaces: { name: string; canvas?: { windows: object[]; area?: { settings?: { canvas?: { view?: { minimap?: boolean } } } } } }[] };
const saved = async (request: APIRequestContext): Promise<Layout> => (await request.get('/api/layout')).json();
const layoutCanvas = (l: Layout) => l.workspaces.find((w) => w.name === 'Layout')?.canvas;

/** Layout as a canvas, with a window named Faraway far to the right of its own. */
async function farCanvas(page: Page, request: APIRequestContext): Promise<void> {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect.poll(async () => !!layoutCanvas(await saved(request))).toBe(true);
	const layout = await saved(request);
	layoutCanvas(layout)!.windows.push({ id: 'cwfar', name: 'Faraway', x: 8000, y: 0, w: 640, h: 440, root: { kind: 'area', id: 'afar', type: 'text', spaces: {} } });
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(theWindow(page)).toHaveCount(1);
}

test('a window out of view isn’t drawn, and zoomed far out windows are outlines (ca3f)', async ({ page, request }) => {
	await farCanvas(page, request);
	await expect(faraway(page)).toHaveCount(0);

	// Zoom to Fit takes in both, far enough out that they're outlines, their editors not drawn.
	await page.getByRole('toolbar', { name: 'Canvas view controls' }).getByRole('button', { name: 'Zoom to Fit' }).click();
	await expect(theWindow(page)).toHaveCount(2);
	await expect(page.getByRole('img', { name: 'Faraway' })).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' })).toHaveCount(0);

	// Double-clicking one zooms in to it, and its editor is drawn.
	await page.getByRole('img', { name: 'Faraway' }).dblclick();
	await expect(faraway(page).getByRole('toolbar', { name: 'Text Editor header' })).toBeVisible();
	await expect(page.getByRole('img', { name: 'Faraway' })).toHaveCount(0);
});

test('the minimap, the Node Editor’s, pans the view and is kept with the canvas (ca3f, 600d)', async ({ page, request }) => {
	await farCanvas(page, request);
	// The Node Editor's buttons at the lower left, as its are.
	const controls = page.getByRole('toolbar', { name: 'Canvas view controls' });
	const plane = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	const at = (await controls.boundingBox())!;
	expect(at.x - plane.x).toBeLessThan(40);
	expect(plane.y + plane.height - (at.y + at.height)).toBeLessThan(40);
	await expect(controls.getByRole('button')).toHaveCount(3);
	await expect(page.getByRole('img', { name: 'Minimap' })).toHaveCount(0);

	await page.getByRole('toolbar', { name: 'Canvas header' }).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Minimap/ }).click();
	const map = page.getByRole('img', { name: 'Minimap' });
	await expect(map).toBeVisible();
	await expect.poll(async () => layoutCanvas(await saved(request))?.area?.settings?.canvas?.view?.minimap).toBe(true);
	// At the lower right.
	const box = (await map.boundingBox())!;
	expect(plane.x + plane.width - (box.x + box.width)).toBeLessThan(40);

	// Its right end is Faraway's.
	await page.mouse.click(box.x + box.width - 12, box.y + box.height / 2);
	await expect(faraway(page)).toHaveCount(1);
});

test('the wheel over the minimap zooms about the view’s middle, not the pointer (H51)', async ({ page, request }) => {
	await farCanvas(page, request);
	await page.getByRole('toolbar', { name: 'Canvas header' }).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Minimap/ }).click();
	const map = (await page.getByRole('img', { name: 'Minimap' }).boundingBox())!;
	const plane = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	const mid = { x: plane.x + plane.width / 2, y: plane.y + plane.height / 2 };
	const before = (await theWindow(page).first().boundingBox())!;

	await page.mouse.move(map.x + map.width / 2, map.y + map.height / 2);
	await page.mouse.wheel(0, 350);
	await expect.poll(async () => (await theWindow(page).first().boundingBox())!.width).toBeLessThan(before.width * 0.9);
	const after = (await theWindow(page).first().boundingBox())!;
	const k = after.width / before.width;
	// The point at the view's middle stays there.
	expect(Math.abs(after.x + (mid.x - before.x) * k - mid.x)).toBeLessThan(2);
	expect(Math.abs(after.y + (mid.y - before.y) * k - mid.y)).toBeLessThan(2);
});

test('the command palette goes to a canvas’s window (ca3f)', async ({ page, request }) => {
	await farCanvas(page, request);
	await page.mouse.move(400, 400);
	await page.keyboard.press('F3');
	await page.getByRole('combobox', { name: 'Search', exact: true }).fill('Faraway');
	await page.keyboard.press('Enter');
	await expect(faraway(page).getByRole('toolbar', { name: 'Text Editor header' })).toBeVisible();
});

test('the command palette finds a note by its words and goes to it (12b0)', async ({ page, request }) => {
	await farCanvas(page, request);
	const layout = await saved(request);
	const canvas = layoutCanvas(layout) as { notes?: object[] };
	canvas.notes = [
		{ id: 'cnfar', x: 8000, y: 600, w: 200, h: 160, text: '# Shopping\n\n- **Tomatoes** for the soup' },
		{ id: 'cpfar', kind: 'picture', image: 'image:' + 'a'.repeat(16), x: 0, y: 900, w: 200, h: 150, text: '' }
	];
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();
	const note = page.locator('[data-canvas-note]').filter({ hasText: 'Tomatoes' });
	await expect(note).toHaveCount(0);

	await page.mouse.move(400, 400);
	await page.keyboard.press('F3');
	// Found by words past its first line, named by its first.
	await page.getByRole('combobox', { name: 'Search', exact: true }).fill('tomatoes');
	await expect(page.getByRole('option', { name: /Shopping/ })).toBeVisible();
	await page.keyboard.press('Enter');
	await expect(note).toBeVisible();
});

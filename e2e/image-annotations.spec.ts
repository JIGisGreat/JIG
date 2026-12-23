/* Annotation layers in the Image Viewer (docs/editors/annotations.md#on-an-image): a stroke drawn
   with D on a picture is kept by the engine in the image's pixels, Y from the bottom, on Note, the
   layer made for it; it's undone and redone; layers are added, renamed and hidden in the
   sidebar's View tab, each an undo step; and the toolbar's Annotate Line draws on the active one. */

import type { Page } from '@playwright/test';
import { expect, openEditor, openLayout, test } from './fixtures.ts';

interface Kept {
	name: string;
	hidden: boolean;
	strokes: number[][];
}

async function putPicture(page: Page, path: string): Promise<void> {
	await openEditor(page);
	const status = await page.evaluate(async (to) => {
		const c = new OffscreenCanvas(64, 32);
		c.getContext('2d')!.fillRect(0, 0, 64, 32);
		const blob = await c.convertToBlob({ type: 'image/png' });
		return (await fetch(`/api/files/raw?path=${encodeURIComponent(to)}`, { method: 'PUT', body: blob })).status;
	}, path);
	expect(status).toBeLessThan(300);
}

const kept = (page: Page) =>
	page.evaluate(async () => {
		const res = await fetch(`/api/annotations?image=${encodeURIComponent('black.png')}`);
		return ((await res.json()) as { layers: Kept[] }).layers;
	});

test('strokes are drawn on an image’s layers and kept by the engine (F36g)', async ({ page }) => {
	await putPicture(page, 'black.png');
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /black\.png/ }).dblclick();

	const img = page.locator('.ic-checker');
	await expect(img).toBeVisible();
	await img.hover();
	await page.keyboard.press('Numpad1');
	await expect.poll(async () => (await img.boundingBox())?.width).toBe(64);
	const box = (await img.boundingBox())!;
	// The toolbar's tools sit at its top, not its middle.
	const sample = (await page.getByRole('button', { name: 'Sample' }).boundingBox())!;
	const bar = (await page.locator('.etb').boundingBox())!;
	expect(sample.y - bar.y).toBeLessThan(40);

	// D and a drag: a freehand stroke, on Note, made for it, 8 pixels from the top of 32.
	await page.mouse.move(box.x + 8, box.y + 8);
	await page.keyboard.down('d');
	await page.mouse.down();
	await page.mouse.move(box.x + 30, box.y + 8, { steps: 8 });
	await page.mouse.move(box.x + 50, box.y + 8, { steps: 8 });
	await page.mouse.up();
	await page.keyboard.up('d');
	await expect(page.locator('.ic-notes polyline')).toHaveCount(1);
	await expect.poll(async () => (await kept(page)).map((l) => l.name)).toEqual(['Note']);
	const [stroke] = (await kept(page))[0].strokes;
	expect(stroke[0]).toBeCloseTo(8, 0);
	expect(stroke[1]).toBeCloseTo(24, 0); // Y from the bottom
	expect(stroke.at(-2)).toBeCloseTo(50, 0);

	await page.keyboard.press('Control+z');
	await expect(page.locator('.ic-notes polyline')).toHaveCount(0);
	await expect.poll(async () => (await kept(page))[0]?.strokes.length ?? 0).toBe(0);
	await page.keyboard.press('Control+Shift+z');
	await expect(page.locator('.ic-notes polyline')).toHaveCount(1);

	// The sidebar's View tab: a layer added, renamed and hidden.
	await page.keyboard.press('n');
	await page.getByRole('tab', { name: 'View' }).click();
	const list = page.getByRole('listbox', { name: 'Annotation layers' });
	await expect(list.getByRole('option')).toHaveCount(1);
	await page.getByRole('button', { name: 'Add an annotation layer' }).click();
	await expect(list.getByRole('option')).toHaveCount(2);
	await list.getByRole('option', { name: 'Note.001', exact: true }).dblclick();
	await page.getByRole('textbox', { name: 'Layer name' }).fill('Arrows');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await kept(page)).map((l) => l.name)).toEqual(['Note', 'Arrows']);

	// The toolbar's Annotate Line draws on the active layer, Arrows.
	await page.getByRole('button', { name: 'Annotate Line' }).click();
	const now = (await img.boundingBox())!; // the sidebar narrowed the area
	await page.mouse.move(now.x + 10, now.y + 20);
	await page.mouse.down();
	await page.mouse.move(now.x + 40, now.y + 28, { steps: 4 });
	await page.mouse.up();
	await expect.poll(async () => (await kept(page))[1]?.strokes.length ?? 0).toBe(1);
	const line = (await kept(page))[1].strokes[0].map(Math.round);
	expect(line).toEqual([10, 12, 40, 4]);

	await list.getByRole('option', { name: 'Note', exact: true }).getByRole('button', { name: 'Hide Layer' }).click();
	await expect.poll(async () => (await kept(page))[0].hidden).toBe(true);
	await expect(page.locator('.ic-notes polyline')).toHaveCount(1);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await kept(page))[0].hidden).toBe(false);
});

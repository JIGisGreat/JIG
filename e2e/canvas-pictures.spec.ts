/* Pictures on a canvas (docs/editors/window/canvas-items.md#pictures-on-a-canvas): Miro's images,
   each an image resource, dropped or pasted onto the plane, scaled by a corner keeping its shape,
   and undone with its import. */

import { expect, openLayout, test } from './fixtures.ts';
import type { APIRequestContext, JSHandle, Page } from '@playwright/test';

const theWindow = (page: Page) => page.locator('[data-canvas-window]');
const pictures = (page: Page) => page.getByRole('img', { name: 'Picture' });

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

/** A 400 by 200 PNG from this computer, carried as a drag or a paste carries it. */
const carrying = (page: Page, name: string): Promise<JSHandle<DataTransfer>> =>
	page.evaluateHandle(async (file) => {
		const c = document.createElement('canvas');
		[c.width, c.height] = [400, 200];
		const g = c.getContext('2d')!;
		g.fillStyle = file === 'one.png' ? '#c33' : '#33c';
		g.fillRect(0, 0, 400, 200);
		const blob = await new Promise<Blob>((done) => c.toBlob((b) => done(b!), 'image/png'));
		const dt = new DataTransfer();
		dt.items.add(new File([blob], file, { type: 'image/png' }));
		return dt;
	}, name);

const saved = async (request: APIRequestContext) =>
	(await (await request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout')?.canvas?.notes ?? [];

const kept = async (request: APIRequestContext) =>
	((await (await request.get('/api/resources/images')).json()).images as { name: string }[]).map((i) => i.name).sort();

test('a picture dropped on the plane is an image resource, scaled keeping its shape and undone with it (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	const plane = page.getByRole('application', { name: 'Canvas' });
	await plane.dispatchEvent('drop', { dataTransfer: await carrying(page, 'one.png'), clientX: at.x, clientY: at.y });
	await expect(pictures(page)).toHaveCount(1);
	await expect(pictures(page).locator('img')).toHaveJSProperty('naturalWidth', 400);
	// At its size, centred where it was let go.
	const box = (await pictures(page).boundingBox())!;
	expect(Math.abs(box.x + box.width / 2 - at.x)).toBeLessThan(3);
	await expect.poll(() => kept(request)).toEqual(['one']);
	await expect.poll(async () => (await saved(request))[0]?.w).toBe(400);
	const note = (await saved(request))[0];
	expect(note).toMatchObject({ kind: 'picture', h: 200 });
	expect(note.image).toMatch(/^image:[0-9a-f]{16}$/);

	// Selected as it's placed, its corner scales it, its shape kept.
	const corner = pictures(page).locator('.re--se');
	const c = (await corner.boundingBox())!;
	await page.mouse.move(c.x + c.width / 2, c.y + c.height / 2);
	await page.mouse.down();
	await page.mouse.move(c.x + c.width / 2 + 100, c.y + c.height / 2 + 10, { steps: 6 });
	await page.mouse.up();
	await expect.poll(async () => (await saved(request))[0]?.w).toBeGreaterThan(450);
	const grown = (await saved(request))[0];
	expect(Math.abs(grown.w - 2 * grown.h)).toBeLessThanOrEqual(1);
	const scaled = (await pictures(page).boundingBox())!;
	expect(scaled.width / box.width).toBeCloseTo(grown.w / 400, 1);

	// Undone twice, it's gone, and its resource with it.
	await page.mouse.move(at.x, at.y + 200);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await saved(request))[0]?.w).toBe(400);
	await page.keyboard.press('Control+z');
	await expect(pictures(page)).toHaveCount(0);
	await expect.poll(() => kept(request)).toEqual([]);
});

test('a picture pasted over the plane is placed at the pointer, and Delete leaves its resource (12b0)', async ({ page, request }) => {
	await convert(page);
	const at = await beside(page);
	await page.mouse.move(at.x, at.y);
	const data = await carrying(page, 'two.png');
	await page.evaluate((dt) => document.body.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })), data);
	await expect(pictures(page)).toHaveCount(1);
	const box = (await pictures(page).boundingBox())!;
	expect(Math.abs(box.y + box.height / 2 - at.y)).toBeLessThan(3);
	await expect.poll(() => kept(request)).toEqual(['two']);

	// Its right-click is its image's, then Delete.
	await pictures(page).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'View Full Size' })).toBeVisible();
	await page.getByRole('menuitem', { name: 'Delete Picture' }).click();
	await expect(pictures(page)).toHaveCount(0);
	await expect.poll(async () => (await saved(request)).length).toBe(0);
	expect(await kept(request)).toEqual(['two']);
});

test("an image dragged from a Resource Manager on the canvas is placed, its drag a label at the pointer (5280, 11be)", async ({ page, request }) => {
	const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==', 'base64');
	expect((await request.post('/api/resources/images/upload?name=Sky', { data: PNG, headers: { 'content-type': 'image/png' } })).ok()).toBe(true);
	// What the drag's picture is: the label's text, which is drawn beside the pointer.
	await page.addInitScript(() => {
		const set = DataTransfer.prototype.setDragImage;
		DataTransfer.prototype.setDragImage = function (el, x, y) {
			(window as unknown as { dragged: string }).dragged = el.textContent ?? '';
			set.call(this, el, x, y);
		};
	});
	await convert(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const tile = page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Sky' });
	const at = await beside(page);
	// A real drag, so the plane's answer to it is what lets it drop.
	await tile.dragTo(page.getByRole('application', { name: 'Canvas' }), { targetPosition: { x: at.x - (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!.x, y: 40 } });
	await expect(pictures(page)).toHaveCount(1);
	expect(await page.evaluate(() => (window as unknown as { dragged: string }).dragged)).toBe('Sky');
	await expect.poll(async () => (await saved(request))[0]?.kind).toBe('picture');
});

test('Shift+A searches, and Add › Image… places a picture picked as a background picture is (f24e, 4d0b)', async ({ page, request }) => {
	const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==', 'base64');
	expect((await request.post('/api/resources/images/upload?name=Sky', { data: PNG, headers: { 'content-type': 'image/png' } })).ok()).toBe(true);
	await convert(page);
	const at = await beside(page);
	await page.mouse.move(at.x, at.y);
	await page.keyboard.press('Shift+A');
	// The search has the focus: typing narrows it, submenus' items too, as the Node Editor's.
	await page.keyboard.type('info');
	await expect(page.getByRole('menuitem', { name: /^Info/ })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: /^Note/ })).toHaveCount(0);
	await page.keyboard.press('Control+a');
	await page.keyboard.type('image');
	await page.getByRole('menuitem', { name: /^Image…/ }).click();
	const dialog = page.getByRole('dialog');
	await dialog.getByText('Resources', { exact: true }).click();
	await dialog.getByRole('option').filter({ hasText: 'Sky' }).click();
	await dialog.getByRole('button', { name: 'Add', exact: true }).click();
	await expect(pictures(page)).toHaveCount(1);
	const box = (await pictures(page).boundingBox())!;
	expect(Math.abs(box.x + box.width / 2 - at.x)).toBeLessThan(8);
	await expect.poll(async () => (await saved(request))[0]?.image).toMatch(/^image:/);
});

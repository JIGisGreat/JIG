/* The Image Viewer (docs/editors/image-viewer.md): a picture opened from the File Browser, framed,
   zoomed to 1:1, sampled, shown by one channel and described in the sidebar; and an Image Viewer
   following Previews, showing the image a run's Preview showed; and an EXR, its layers picked in
   the header and its values sampled as stored; each drawn on the GPU through the view transform,
   read back from the canvas (F36c). */

import type { Locator, Page } from '@playwright/test';
import { makeExr } from './exr-file.ts';
import { makePng } from './png-file.ts';
import { expect, openEditor, openLayout, overCanvas, test } from './fixtures.ts';

/** A 64×32 PNG, its left half opaque red and its right half clear, put in the files folder. */
async function putPicture(page: Page, path: string): Promise<void> {
	await openEditor(page);
	const status = await page.evaluate(async (to) => {
		const c = new OffscreenCanvas(64, 32);
		const g = c.getContext('2d')!;
		g.fillStyle = '#ff0000';
		g.fillRect(0, 0, 32, 32);
		const blob = await c.convertToBlob({ type: 'image/png' });
		return (await fetch(`/api/files/raw?path=${encodeURIComponent(to)}`, { method: 'PUT', body: blob })).status;
	}, path);
	expect(status).toBeLessThan(300);
}

/** The canvas's pixel at a point on the page, as drawn: eight bits a channel, premultiplied. */
async function drawn(page: Page, x: number, y: number): Promise<number[]> {
	return page.locator('.ic-canvas').evaluate((c: HTMLCanvasElement, at) => {
		const gl = c.getContext('webgl2')!;
		const r = c.getBoundingClientRect();
		const px = Math.floor(((at.x - r.left) / r.width) * c.width);
		const py = c.height - 1 - Math.floor(((at.y - r.top) / r.height) * c.height);
		const out = new Uint8Array(4);
		gl.readPixels(px, py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, out);
		return [...out];
	}, { x, y });
}

/** How far the canvas's pixel at a point is from what's expected: its channel most off. */
const off = async (page: Page, x: number, y: number, expected: number[]) =>
	Math.max(...(await drawn(page, x, y)).map((v, i) => Math.abs(v - expected[i])));

/** Type a number into a `NumberField`: Enter on its slider makes it a text field, unless focus came
    from a text input or a radio, which edits at once (E102: Tab edits the next field), so Enter then
    would commit it unchanged. */
async function setNumber(page: Page, within: Locator, name: string, value: string) {
	await within.getByRole('slider', { name }).focus();
	const field = within.getByRole('textbox', { name });
	if (!(await field.isVisible())) await page.keyboard.press('Enter');
	await field.fill(value);
	await page.keyboard.press('Enter');
}

test('a picture opens in an Image Viewer, framed, zoomed, sampled and described (F36a)', async ({ page }) => {
	await putPicture(page, 'red.png');
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /red\.png/ }).dblclick();

	const header = page.getByRole('toolbar', { name: 'Image Viewer header' });
	const img = page.locator('.ic-checker');
	await expect(img).toBeVisible();
	// Home frames it at a power of two that fits; Numpad 1 is 1:1.
	await expect(header.getByText(/^\d+:1$/)).toBeVisible();
	await img.hover();
	await page.keyboard.press('Numpad1');
	await expect(header.getByText('1:1', { exact: true })).toBeVisible();
	await expect.poll(async () => (await img.boundingBox())?.width).toBe(64);

	// Sample: a left-drag shows the pixel under the pointer, Y from the bottom.
	const box = (await img.boundingBox())!;
	await page.mouse.move(box.x + 4.5, box.y + 2.5);
	await page.mouse.down();
	const sample = page.locator('.sl');
	await expect(sample).toContainText('X: 4');
	await expect(sample).toContainText('Y: 29');
	await expect(sample).toContainText('R 255');
	await expect(sample).toContainText('A 255');
	await page.mouse.move(box.x + 40.5, box.y + 2.5);
	await expect(sample).toContainText('A 0');
	await page.mouse.up();
	await expect(sample).toHaveCount(0);

	// Drawn on the GPU as it was, through Standard; the clear half not at all.
	expect(await drawn(page, box.x + 4.5, box.y + 2.5)).toEqual([255, 0, 0, 255]);
	expect(await drawn(page, box.x + 40.5, box.y + 2.5)).toEqual([0, 0, 0, 0]);

	// Colour Management: Raw shows the linear values, a stop down halves them, Gamma 2 their root.
	await header.getByRole('button', { name: 'Colour Management: Standard' }).click();
	const panel = page.getByRole('dialog');
	await panel.getByRole('radio', { name: 'Raw' }).locator('..').click();
	await expect(header.getByRole('button', { name: 'Colour Management: Raw' })).toBeVisible();
	await setNumber(page, panel, 'Exposure', '-1');
	await expect.poll(() => off(page, box.x + 4.5, box.y + 2.5, [128, 0, 0, 255])).toBeLessThanOrEqual(1);
	await setNumber(page, panel, 'Gamma', '2');
	await expect.poll(() => off(page, box.x + 4.5, box.y + 2.5, [180, 0, 0, 255])).toBeLessThanOrEqual(1);
	// Sample's values are before the transform; its swatch is what's shown.
	await page.keyboard.press('Escape');
	await page.mouse.move(box.x + 4.5, box.y + 2.5);
	await page.mouse.down();
	await expect(sample).toContainText('R 255');
	await expect(sample).toContainText('#B40000');
	await page.mouse.up();
	await header.getByRole('button', { name: 'Colour Management: Raw' }).click();
	await panel.getByRole('radio', { name: 'Standard' }).locator('..').click();
	await setNumber(page, panel, 'Exposure', '0');
	await setNumber(page, panel, 'Gamma', '1');
	await page.keyboard.press('Escape');

	// Display Channels: Alpha draws it as grey, opaque.
	await header.getByRole('button', { name: /Display Channels/ }).click();
	await page.getByRole('menuitem', { name: 'Alpha', exact: true }).click();
	await expect.poll(() => drawn(page, box.x + 4.5, box.y + 2.5)).toEqual([255, 255, 255, 255]);
	expect(await drawn(page, box.x + 40.5, box.y + 2.5)).toEqual([0, 0, 0, 255]);

	// The sidebar says what it is.
	await page.mouse.move(box.x + 4.5, box.y + 2.5);
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar).toContainText('64 × 32 px');
	await expect(sidebar).toContainText('PNG');
	await expect(sidebar).toContainText('red.png');
});

test('an Image Viewer following Previews shows the image a run previewed (F36a)', async ({ page, request }) => {
	await putPicture(page, 'red.png');
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].nodes = [
		{ id: 'load', type: 'image.load', position: [-400, 0], values: { path: 'red.png' }, properties: {} },
		{ id: 'view', type: 'utility.preview', position: [-100, 200] },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	doc.groups[doc.root].links = [
		{ id: 'l1', from: ['load', 'image'], to: ['view', 'value'] },
		{ id: 'l2', from: ['load', 'width'], to: ['out', 'text'] }
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Image Viewer', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Image Viewer header' });
	await header.getByRole('button', { name: 'Follow Previews' }).click();
	await expect(page.getByText('No Preview has shown an image yet')).toBeVisible();

	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	await expect(page.locator('.ic-checker')).toBeVisible();
	await expect(header.getByRole('textbox', { name: 'Image name' })).toHaveValue('Preview');
});

test('an EXR opens a layer at a time and Sample reads its values as stored (F36b)', async ({ page }) => {
	await openEditor(page);
	const exr = [...makeExr(8, 4, { R: 2, G: 0.5, B: 0, A: 1, 'diffuse.R': 0.25, 'diffuse.G': 0.5, 'diffuse.B': 0.75 })];
	const status = await page.evaluate(async (bytes) => (await fetch('/api/files/raw?path=shot.exr', { method: 'PUT', body: new Uint8Array(bytes) })).status, exr);
	expect(status).toBeLessThan(300);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /shot\.exr/ }).dblclick();

	const header = page.getByRole('toolbar', { name: 'Image Viewer header' });
	const img = page.locator('.ic-checker');
	await expect(img).toBeVisible();
	await expect(header.getByRole('button', { name: 'Layer: Unnamed' })).toBeVisible();

	// Sample gives the values as stored: red past 1.
	await img.hover();
	await page.keyboard.press('Numpad1');
	const box = (await img.boundingBox())!;
	await page.mouse.move(box.x + 2.5, box.y + 1.5);
	await page.mouse.down();
	const sample = page.locator('.sl');
	await expect(sample).toContainText('R 2.000');
	await expect(sample).toContainText('G 0.500');
	await page.mouse.up();
	// Drawn from its half floats: red past 1 clipped by Standard, a stop down still clipped,
	// two stops down shown; AgX rolls it off below white, as `view-transform.ts` works it out.
	await expect.poll(() => off(page, box.x + 2.5, box.y + 1.5, [255, 188, 0, 255])).toBeLessThanOrEqual(1);
	await header.getByRole('button', { name: 'Colour Management: Standard' }).click();
	const panel = page.getByRole('dialog');
	await setNumber(page, panel, 'Exposure', '-2');
	await expect.poll(() => off(page, box.x + 2.5, box.y + 1.5, [188, 99, 0, 255])).toBeLessThanOrEqual(1);
	await setNumber(page, panel, 'Exposure', '0');
	await panel.getByRole('radio', { name: 'AgX' }).locator('..').click();
	await expect.poll(() => off(page, box.x + 2.5, box.y + 1.5, [234, 179, 98, 255])).toBeLessThanOrEqual(2);
	await page.keyboard.press('Escape');

	// Another layer is read in.
	await header.getByRole('button', { name: 'Layer: Unnamed' }).click();
	await page.getByRole('menuitem', { name: 'diffuse', exact: true }).click();
	await expect(header.getByRole('button', { name: 'Layer: diffuse' })).toBeVisible();
	await img.hover();
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar).toContainText('EXR');
	await expect(sidebar).toContainText('Half float');
	const moved = (await img.boundingBox())!;
	await page.mouse.move(moved.x + 2.5, moved.y + 1.5);
	await page.mouse.down();
	await expect(sample).toContainText('R 0.250');
	await page.mouse.up();
});

test('a clear pixel keeps its colour, shown by Display Channels’ Colour and Sample (F36c)', async ({ page }) => {
	await openEditor(page);
	const png = [...makePng(4, 4, [0, 128, 255, 0])];
	const status = await page.evaluate(async (bytes) => (await fetch('/api/files/raw?path=clear.png', { method: 'PUT', body: new Uint8Array(bytes) })).status, png);
	expect(status).toBeLessThan(300);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /clear\.png/ }).dblclick();

	const header = page.getByRole('toolbar', { name: 'Image Viewer header' });
	const box = (await page.locator('.ic-checker').boundingBox())!;
	const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
	expect(await drawn(page, x, y)).toEqual([0, 0, 0, 0]);
	await page.mouse.move(x, y);
	await page.mouse.down();
	await expect(page.locator('.sl')).toContainText('G 128');
	await expect(page.locator('.sl')).toContainText('B 255');
	await page.mouse.up();
	await header.getByRole('button', { name: /Display Channels/ }).click();
	await page.getByRole('menuitem', { name: 'Colour', exact: true }).click();
	await expect.poll(() => off(page, x, y, [0, 128, 255, 255])).toBeLessThanOrEqual(1);
});

test("the Image Viewer's browser shows the image pointed at in its details (E93)", async ({ page }) => {
	await putPicture(page, 'red.png');
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /red\.png/ }).dblclick();
	const header = page.getByRole('toolbar', { name: 'Image Viewer header' });
	await expect(page.locator('.ic-checker')).toBeVisible();

	await header.getByRole('button', { name: 'Browse Images' }).click();
	const menu = page.getByRole('menu', { name: 'Images' });
	await menu.getByRole('menuitem', { name: 'red.png' }).hover();
	const picture = menu.getByRole('img', { name: 'red.png' });
	await expect(picture).toHaveAttribute('src', /red\.png/);
	await expect.poll(() => picture.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(64);
	// One without a picture shows none.
	await menu.getByRole('menuitem', { name: 'Follow Previews' }).hover();
	await expect(menu.locator('.md-picture')).toHaveCount(0);
});

test('Frame All fits the picture in what an overlapping toolbar and sidebar leave, the tools in a column (E100)', async ({ page }) => {
	await putPicture(page, 'red.png');
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /red\.png/ }).dblclick();
	const img = page.locator('.ic-checker');
	await expect(img).toBeVisible();

	// The tools stand one above the next.
	const tools = page.getByRole('toolbar', { name: 'Annotate' }).getByRole('button');
	const first = (await tools.nth(0).boundingBox())!;
	const second = (await tools.nth(1).boundingBox())!;
	expect(second.y).toBeGreaterThan(first.y + first.height - 1);
	expect(Math.abs(second.x - first.x)).toBeLessThan(2);

	// Overlap on: the body runs under both regions, and Home frames the picture between them.
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	const toolbar = page.getByRole('complementary', { name: 'Toolbar' });
	await img.hover();
	await page.keyboard.press('n');
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	await sidebar.getByRole('combobox', { name: /^Overlap/ }).click();
	await page.getByRole('option', { name: 'On', exact: true }).click();
	await img.hover();
	await page.keyboard.press('Home');
	const between = async () => {
		const [i, t, s] = [(await img.boundingBox())!, (await toolbar.boundingBox())!, (await sidebar.boundingBox())!];
		return i.x >= t.x + t.width - 1 && i.x + i.width <= s.x + 1;
	};
	await expect.poll(between).toBe(true);
});

/* The 3D Viewer (docs/editors/3d-viewer.md): an OBJ opened through the file dialog, drawn by
   three.js from the engine's binary glTF, its parts listed in the sidebar, looked at from the
   numpad's views, a part picked by clicking it, and Statistics over the view; a mesh's many
   placings drawn instanced, each a part to pick; Material Preview
   drawing its material's MaterialX document; and a 3D file's
   thumbnail in the File Browser, drawn and kept by the engine, its double-click opening it. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const CUBE = `mtllib cube.mtl
o Cube
v -1 -1 -1
v 1 -1 -1
v 1 1 -1
v -1 1 -1
v -1 -1 1
v 1 -1 1
v 1 1 1
v -1 1 1
usemtl Red
f 1 4 3 2
f 5 6 7 8
f 1 2 6 5
f 2 3 7 6
f 3 4 8 7
f 4 1 5 8
o Wire
v 0 0 5
v 0 1 5
l 9 10
`;

/** How many of the view's pixels are mostly red, from a screenshot read back in the page. */
async function reds(page: Page): Promise<number> {
	const shot = (await page.locator('.v3-body canvas').screenshot()).toString('base64');
	return page.evaluate(async (data) => {
		const picture = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
		const c = new OffscreenCanvas(picture.width, picture.height);
		const g = c.getContext('2d')!;
		g.drawImage(picture, 0, 0);
		const px = g.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 0; i < px.length; i += 4) if (px[i] > 120 && px[i] > px[i + 1] * 2 && px[i] > px[i + 2] * 2) n++;
		return n;
	}, shot);
}

async function openViewer(page: Page, file = /cube\.obj/): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: '3D Viewer', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Geometry' }).getByRole('option', { name: file }).dblclick();
}

/** A glTF of one square, a mesh named Tile, placed three times along X: the engine sends its
    placings to the viewer as one instanced node (H102). */
function tiles(): string {
	const at = new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]);
	const data = Buffer.from(at.buffer).toString('base64');
	return JSON.stringify({
		asset: { version: '2.0' },
		buffers: [{ byteLength: at.byteLength, uri: `data:application/octet-stream;base64,${data}` }],
		bufferViews: [{ buffer: 0, byteLength: at.byteLength }],
		accessors: [{ bufferView: 0, componentType: 5126, count: 6, type: 'VEC3', min: [-1, -1, 0], max: [1, 1, 0] }],
		meshes: [{ name: 'Tile', primitives: [{ attributes: { POSITION: 0 } }] }],
		nodes: [-3, 0, 3].map((x) => ({ mesh: 0, translation: [x, 0, 0] })),
		scenes: [{ nodes: [0, 1, 2] }]
	});
}

test('an OBJ opens in a 3D Viewer, its parts listed, its views and a part picked (F42b)', async ({ page, request }) => {
	await request.put('/api/files/text', { data: { path: 'cube.obj', text: CUBE, overwrite: true } });
	await request.put('/api/files/text', { data: { path: 'cube.mtl', text: 'newmtl Red\nKd 1 0 0\n', overwrite: true } });
	await openViewer(page);

	const header = page.getByRole('toolbar', { name: '3D Viewer header' });
	await expect(header).toBeVisible();
	const view = page.locator('.v3-body');
	await expect(view.locator('canvas')).toBeVisible();
	await expect(view).toContainText('User Perspective');
	// Shaded as Material Preview, the red drawn from its MaterialX document without a word
	// from the loader, and back to Solid.
	const warned: string[] = [];
	page.on('console', (m) => {
		if (m.type() === 'warning' && m.text().includes('Material Preview')) warned.push(m.text());
	});
	await header.getByRole('radio', { name: 'Material Preview' }).locator('..').click();
	await expect.poll(() => reds(page)).toBeGreaterThan(500);
	expect(warned).toEqual([]);
	await header.getByRole('radio', { name: 'Solid' }).locator('..').click();

	// The sidebar: what it is, and its parts.
	await view.hover();
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar).toContainText('Faces');
	await expect(sidebar.getByRole('option', { name: 'Wire' })).toBeVisible();
	await sidebar.getByRole('option', { name: 'Cube' }).click();
	await expect(sidebar.getByRole('option', { name: 'Cube' })).toHaveAttribute('aria-selected', 'true');

	// The numpad's views, and Perspective or Orthographic.
	await view.hover();
	await page.keyboard.press('Numpad1');
	await expect(view).toContainText('Front Perspective');
	await page.keyboard.press('Numpad5');
	await expect(view).toContainText('Front Orthographic');
	await page.keyboard.press('Control+Numpad7');
	await expect(view).toContainText('Bottom Orthographic');
	// Frame Selected centres the cube; with nothing selected, a click on it picks it again.
	await page.keyboard.press('NumpadDecimal');
	await page.keyboard.press('Alt+a');
	await expect(sidebar.getByRole('option', { name: 'Cube' })).toHaveAttribute('aria-selected', 'false');
	await page.keyboard.press('Numpad1');
	const box = (await view.boundingBox())!;
	await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
	await expect(sidebar.getByRole('option', { name: 'Cube' })).toHaveAttribute('aria-selected', 'true');
	await expect(view).toContainText('Cube');
	await page.getByRole('button', { name: 'Overlays' }).click();
	await page.getByRole('menuitem', { name: 'Statistics' }).click();
	await expect(view).toContainText('Triangles');
	await expect(view.locator('.v3-stats')).toContainText('1 / 2');
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/view3d.png` });
});

test('a mesh placed many times is drawn instanced, each placing a part picked by clicking it (H102)', async ({ page, request }) => {
	await request.put('/api/files/text', { data: { path: 'tiles.gltf', text: tiles(), overwrite: true } });
	await openViewer(page, /tiles\.gltf/);
	const view = page.locator('.v3-body');
	await expect(view.locator('canvas')).toBeVisible();
	await view.hover();
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	const parts = sidebar.getByRole('option', { name: 'Tile' });
	await expect(parts).toHaveCount(3);
	// Looked at from the front, all three framed, a click on the middle one picks it alone.
	await view.hover();
	await page.keyboard.press('Numpad1');
	await page.keyboard.press('Home');
	const box = (await view.boundingBox())!;
	await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
	await expect(parts.nth(1)).toHaveAttribute('aria-selected', 'true');
	await expect(parts.nth(0)).toHaveAttribute('aria-selected', 'false');
	await expect(parts.nth(2)).toHaveAttribute('aria-selected', 'false');
	await page.getByRole('button', { name: 'Overlays' }).click();
	await page.getByRole('menuitem', { name: 'Statistics' }).click();
	await expect(view.locator('.v3-stats')).toContainText('1 / 3');
	await expect(view.locator('.v3-stats')).toContainText('Triangles');
});

test('a 3D file has a thumbnail in the File Browser, kept by the engine, and opens with a double-click (F42c)', async ({ page, request }) => {
	await request.put('/api/files/text', { data: { path: 'cube.obj', text: CUBE, overwrite: true } });
	await request.put('/api/files/text', { data: { path: 'cube.mtl', text: 'newmtl Red\nKd 1 0 0\n', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.locator('label[data-tooltip="Thumbnails"]').click();

	// Drawn by the viewer's renderer and sent to the engine, then shown from it.
	const card = page.getByRole('option', { name: /cube\.obj/ });
	const img = card.locator('img');
	await expect(img).toHaveAttribute('src', /\/api\/geometry\/thumbnail/);
	await expect.poll(() => img.evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth)).toBeGreaterThan(0);
	const kept = await request.get((await img.getAttribute('src'))!);
	expect(kept.status()).toBe(200);
	expect(kept.headers()['content-type']).toBe('image/png');
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/view3d-thumbnail.png` });

	await card.dblclick();
	await expect(page.getByRole('toolbar', { name: '3D Viewer header' })).toBeVisible();
	await expect(page.locator('.v3-body canvas')).toBeVisible();
});

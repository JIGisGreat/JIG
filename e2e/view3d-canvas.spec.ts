/* The 3D Viewer in a canvas workspace's window (docs/editors/window/canvases.md): the
   window is CSS-scaled, and the renderer keeps the size the editor is laid out at through a zoom
   out and back in. */

import { expect, openLayout, putLayout, test } from './fixtures.ts';

/** A glTF of one square. */
function tile(): string {
	const at = new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]);
	return JSON.stringify({
		asset: { version: '2.0' },
		buffers: [{ byteLength: at.byteLength, uri: `data:application/octet-stream;base64,${Buffer.from(at.buffer).toString('base64')}` }],
		bufferViews: [{ buffer: 0, byteLength: at.byteLength }],
		accessors: [{ bufferView: 0, componentType: 5126, count: 6, type: 'VEC3', min: [-1, -1, 0], max: [1, 1, 0] }],
		meshes: [{ name: 'Tile', primitives: [{ attributes: { POSITION: 0 } }] }],
		nodes: [{ mesh: 0 }],
		scenes: [{ nodes: [0] }]
	});
}

test('the 3D Viewer’s renderer keeps the editor’s laid-out size through a canvas zoom out and in', async ({ page, request }) => {
	await request.put('/api/files/text', { data: { path: 'tile.gltf', text: tile(), overwrite: true } });
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect.poll(async () => !!(((await (await request.get('/api/layout')).json()) as { workspaces: { name: string; canvas?: object }[] }).workspaces.find((w) => w.name === 'Layout')?.canvas)).toBe(true);
	const layout = (await (await request.get('/api/layout')).json()) as { workspaces: { name: string; canvas?: { windows: object[] } }[] };
	layout.workspaces.find((w) => w.name === 'Layout')!.canvas!.windows = [
		{ id: 'cw3d', name: '3D Viewer', x: 40, y: 40, w: 640, h: 440, root: { kind: 'area', id: 'a3d', type: 'view3d', spaces: {} } }
	];
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();

	const win = page.locator('[data-canvas-window]');
	await win.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Geometry' }).getByRole('option', { name: /tile\.gltf/ }).dblclick();
	const body = win.locator('.v3-body');
	const surface = body.locator('canvas');
	await expect(surface).toBeVisible();

	/** The renderer's canvas against the editor, as drawn: the canvas must cover it, whatever the window's scale. */
	const sizes = () => body.evaluate((el) => {
		const c = el.querySelector('canvas')!.getBoundingClientRect(), e = el.getBoundingClientRect();
		return { editor: [Math.round(e.width), Math.round(e.height)], canvas: [Math.round(c.width), Math.round(c.height)] };
	});
	const fills = async () => {
		const s = await sizes();
		return Math.abs(s.canvas[0] - s.editor[0]) <= 1 && Math.abs(s.canvas[1] - s.editor[1]) <= 1;
	};
	await expect.poll(async () => (await sizes()).editor[0]).toBeGreaterThan(300);
	expect(await fills()).toBe(true);

	const controls = page.getByRole('toolbar', { name: 'Canvas view controls' });
	const drawn = async () => (await body.boundingBox())!.width;
	const full = await drawn();
	for (let i = 0; i < 3; i++) await controls.getByRole('button', { name: 'Zoom Out' }).click();
	await expect.poll(drawn).toBeLessThan(full * 0.7);
	// Anything that resizes the editor while zoomed out, the sidebar opening, measures it again.
	await body.hover();
	await page.keyboard.press('n');
	await expect(win.getByRole('complementary', { name: 'Sidebar' })).toBeVisible();
	await page.waitForTimeout(800);
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/fix-3d-canvas-${process.env.JIG_SHOT_NAME ?? 'after'}-zoomed-out.png` });
	await expect.poll(fills).toBe(true);
	await page.keyboard.press('n');
	await expect(win.getByRole('complementary', { name: 'Sidebar' })).toHaveCount(0);
	for (let i = 0; i < 3; i++) await controls.getByRole('button', { name: 'Zoom In' }).click();
	await expect.poll(drawn).toBeGreaterThan(full * 0.95);
	// Settled back at its first zoom, the picture fills the editor again, not its top left.
	await expect.poll(fills).toBe(true);
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/fix-3d-canvas-${process.env.JIG_SHOT_NAME ?? 'after'}.png` });
});

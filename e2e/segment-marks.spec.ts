/* Marking a picture for Segment (docs/editors/image-viewer.md#marking-for-segment): a Marks
   input's Draw runs up to the node giving the picture and opens it in the pop-up Image Viewer,
   where Point (Ctrl to leave out) and Box draw marks, written to the node in the picture's pixels,
   Y from the bottom; right-clicking one deletes it. */

import type { Page } from '@playwright/test';
import { expect, openEditor, openLayout, overCanvas, test } from './fixtures.ts';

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

test('Draw opens the picture to mark, and each mark is the node’s (F39e)', async ({ page, request }) => {
	await putPicture(page, 'black.png');
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].nodes = [
		{ id: 'load', type: 'image.load', position: [-500, 0], values: { path: 'black.png' }, properties: {} },
		{ id: 'seg', type: 'image.segment', position: [-150, 0] },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	doc.groups[doc.root].links = [{ id: 'l1', from: ['load', 'image'], to: ['seg', 'image'] }];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);

	const seg = page.locator('.svelte-flow__node[data-id="seg"]');
	await seg.getByRole('button', { name: 'Draw', exact: true }).click();
	const img = page.locator('.ic-checker');
	await expect(img).toBeVisible();
	await expect(page.getByRole('button', { name: 'Point', exact: true })).toHaveClass(/solid/);
	await img.hover();
	await page.keyboard.press('Numpad1');
	await expect.poll(async () => (await img.boundingBox())?.width).toBe(64);
	const box = (await img.boundingBox())!;

	// A point 8 from the left and 8 from the top: Y 24 from the bottom of 32.
	await page.mouse.click(box.x + 8, box.y + 8);
	await expect(seg.getByRole('button', { name: '1 mark' })).toBeVisible();
	await page.keyboard.down('Control');
	await page.mouse.click(box.x + 40, box.y + 20);
	await page.keyboard.up('Control');
	await page.getByRole('button', { name: 'Box', exact: true }).click();
	await page.mouse.move(box.x + 20, box.y + 4);
	await page.mouse.down();
	await page.mouse.move(box.x + 50, box.y + 28, { steps: 6 });
	await page.mouse.up();
	await expect(seg.getByRole('button', { name: '3 marks' })).toBeVisible();
	await expect(page.locator('.ml-point')).toHaveCount(2);
	await expect(page.locator('.ml-point.is-out')).toHaveCount(1);
	await expect(page.locator('.ml-box')).toHaveCount(1);
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/segment-marks.png` });

	// Right-click the first point: Delete Mark.
	await page.mouse.click(box.x + 8, box.y + 8, { button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Mark' }).click();
	await expect(seg.getByRole('button', { name: '2 marks' })).toBeVisible();

	// Closed, and saved with the workflow: the box from the bottom left.
	await page.keyboard.press('Escape');
	await expect(img).toHaveCount(0);
	await overCanvas(page, 600, 300);
	await page.keyboard.press('Control+s');
	await expect.poll(async () => {
		const saved = await (await request.get('/api/workflows/default-text-basics')).json();
		return saved.groups[saved.root].nodes.find((n: { id: string }) => n.id === 'seg')?.values?.marks;
	}).toEqual({ points: [[40, 12, 0]], boxes: [[20, 4, 50, 28]] });
});

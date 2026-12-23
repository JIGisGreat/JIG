/* The File Browser's sidebar (docs/editors/file-browser/browsing.md): a picture it can't draw says
   why, a damaged one and a kind the browser never draws (an EXR) alike, with no broken picture. */

import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { makeExr } from './exr-file.ts';
import { expect, openLayout, test } from './fixtures.ts';

test('a picture the browser won’t draw says so in the sidebar, not with a broken picture (QA-130)', async ({ page }) => {
	const health = await (await page.request.get('/api/health')).json();
	writeFileSync(join(health.paths.files, 'broken.png'), Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(64, 7)]));
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /broken\.png/ }).click();
	const sidebar = page.locator('.fs');
	if (!(await sidebar.isVisible())) await page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Sidebar', exact: true }).click();
	await expect(sidebar.getByText('No preview: the picture is too large to draw here, or damaged.')).toBeVisible();
	await expect(sidebar.locator('img')).toHaveCount(0);
});

test('an EXR in the sidebar says the browser can’t draw it, not that it’s damaged', async ({ page }) => {
	const health = await (await page.request.get('/api/health')).json();
	writeFileSync(join(health.paths.files, 'render.exr'), makeExr(4, 4, { R: 1, G: 0.5, B: 0 }));
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /render\.exr/ }).click();
	const sidebar = page.locator('.fs');
	if (!(await sidebar.isVisible())) await page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Sidebar', exact: true }).click();
	await expect(sidebar.getByText("No preview: EXR pictures can't be drawn here. View opens it in the Image Viewer.")).toBeVisible();
	await expect(sidebar.locator('img')).toHaveCount(0);
});

test('a Photoshop file says the browser can’t draw it, and doesn’t send View to the Image Viewer', async ({ page }) => {
	const health = await (await page.request.get('/api/health')).json();
	writeFileSync(join(health.paths.files, 'layers.psd'), Buffer.concat([Buffer.from('8BPS'), Buffer.alloc(64, 1)]));
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /layers\.psd/ }).click();
	const sidebar = page.locator('.fs');
	if (!(await sidebar.isVisible())) await page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Sidebar', exact: true }).click();
	await expect(sidebar.getByText("No preview: PSD pictures can't be drawn here.", { exact: true })).toBeVisible();
	await expect(sidebar.locator('img')).toHaveCount(0);
});

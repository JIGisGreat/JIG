/* The Media Player (docs/editors/video-player.md): a video opened from the File Browser, its frames
   drawn on the GPU through the view transform, stepped and jumped with Blender's keys, played,
   sampled, described in the sidebar with its scopes; a file the browser can't play shown through
   a proxy; and a Preview's Media opened in one from its right-click. */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, overCanvas, test } from './fixtures.ts';

/** Two seconds of red at 25 fps with a tone, as `name`'s kind of file. */
function clip(name: string): Buffer {
	const dir = mkdtempSync(join(tmpdir(), 'jig-clip-'));
	try {
		const path = join(dir, name);
		execFileSync('ffmpeg', [
			...['-v', 'error', '-f', 'lavfi', '-i', 'nullsrc=size=320x240:rate=25:duration=2,format=gbrp,geq=r=255:g=0:b=0'],
			...['-f', 'lavfi', '-i', 'sine=duration=2', '-shortest'],
			...['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', path]
		]);
		return readFileSync(path);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
}

async function put(request: APIRequestContext, name: string): Promise<void> {
	expect((await request.put(`/api/files/raw?path=${name}`, { data: clip(name) })).ok()).toBe(true);
}

/** The canvas's pixel at its centre, as drawn. */
async function centre(page: Page): Promise<number[]> {
	return page.locator('.vc-canvas').evaluate((c: HTMLCanvasElement) => {
		const gl = c.getContext('webgl2')!;
		const out = new Uint8Array(4);
		gl.readPixels(Math.floor(c.width / 2), Math.floor(c.height / 2), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, out);
		return [...out];
	});
}

async function openFromFiles(page: Page, name: RegExp): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name }).dblclick();
}

test('a video opens in a Media Player, stepped, played, sampled and described (F40b)', async ({ page, request }) => {
	await put(request, 'red.mp4');
	await openFromFiles(page, /red\.mp4/);

	const header = page.getByRole('toolbar', { name: 'Media Player header' });
	await expect(header).toBeVisible();
	// Played as it is: H.264 in an MP4 needs no proxy.
	await expect(page.locator('.vc-video')).toHaveAttribute('data-src', /^\/api\/files\/raw\?path=.*red\.mp4$/);
	await expect.poll(async () => (await centre(page))[0]).toBeGreaterThan(240);
	expect((await centre(page))[1]).toBeLessThan(20);

	// Blender's keys: Right a frame on, Shift+Right the last, Shift+Left the first.
	const frame = page.getByRole('slider', { name: 'Frame' });
	await page.locator('.vc').hover();
	await expect(frame).toHaveAttribute('aria-valuenow', '1');
	await page.keyboard.press('ArrowRight');
	await expect(frame).toHaveAttribute('aria-valuenow', '2');
	await page.keyboard.press('Shift+ArrowRight');
	await expect(frame).toHaveAttribute('aria-valuenow', '50');
	await expect(page.locator('.vt-time')).toContainText('00:00:01:24 / 00:00:02:00');
	await page.keyboard.press('Shift+ArrowLeft');
	await expect(frame).toHaveAttribute('aria-valuenow', '1');

	// Space plays and pauses.
	await page.keyboard.press('Space');
	await expect.poll(async () => Number(await frame.getAttribute('aria-valuenow'))).toBeGreaterThan(3);
	await page.keyboard.press('Space');
	await expect(page.getByRole('button', { name: 'Play (Space)' })).toBeVisible();

	// Sample reads the frame shown.
	const box = (await page.locator('.vc').boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await page.mouse.down();
	await expect(page.locator('.sl')).toContainText(/R 25[0-5]/);
	await page.mouse.up();

	// The sidebar: what it is, and its scopes.
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar).toContainText('320 × 240 px');
	await expect(sidebar).toContainText('25 fps');
	await expect(sidebar).toContainText('h264');
	await expect(sidebar).toContainText('The file as it is');
	await sidebar.getByRole('tab', { name: 'Scopes' }).click();
	await expect(sidebar.getByRole('img', { name: /Histogram/ })).toBeVisible();
	await expect(sidebar.getByRole('img', { name: /Vectorscope/ })).toBeVisible();
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/video-player.png` });
});

test('played on with Loop, the time starts again with the clip (F40e1)', async ({ page, request }) => {
	await put(request, 'red.mp4');
	await openFromFiles(page, /red\.mp4/);
	await expect.poll(async () => (await centre(page))[0]).toBeGreaterThan(240);
	await page.locator('.vc').hover();
	await page.keyboard.press('Space');
	// Two seconds of clip, played past its end: never more than its length.
	const frame = page.getByRole('slider', { name: 'Frame' });
	const seen: number[] = [];
	for (let i = 0; i < 30; i++) {
		seen.push(Number(await frame.getAttribute('aria-valuenow')));
		await page.waitForTimeout(100);
	}
	await page.keyboard.press('Space');
	expect(Math.max(...seen)).toBeLessThanOrEqual(50);
	// It went round: a frame after a later, smaller one.
	expect(seen.some((f, i) => i > 0 && f < seen[i - 1])).toBe(true);
	const [now] = (await page.locator('.vt-time').textContent())!.split(' / ');
	expect(now <= '00:00:02:00').toBe(true);
});

test('a file the browser can’t play is played through a proxy (F40b)', async ({ page, request }) => {
	await put(request, 'red.mkv');
	await openFromFiles(page, /red\.mkv/);
	await expect(page.locator('.vc-video')).toHaveAttribute('data-src', /^\/api\/media\/proxies\/[0-9a-f]{16}$/);
	await expect.poll(async () => (await centre(page))[0]).toBeGreaterThan(240);
});

test('a Preview’s Media opens in a Media Player from its right-click (F40b)', async ({ page, request }) => {
	await put(request, 'red.mp4');
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].nodes = [
		{ id: 'load', type: 'media.load', position: [-500, 0], values: { path: 'red.mp4' }, properties: {} },
		{ id: 'trim', type: 'media.trim', position: [-250, 0], values: { start: 0.5, end: 1.5 }, properties: {} },
		{ id: 'view', type: 'utility.preview', position: [0, 200] },
		{ id: 'out', type: 'core.group_output', position: [300, 0] }
	];
	doc.groups[doc.root].interface.outputs = [{ id: 'a', name: 'A', type: 'media' }];
	doc.groups[doc.root].links = [
		{ id: 'l1', from: ['load', 'media'], to: ['trim', 'media'] },
		{ id: 'l2', from: ['trim', 'media'], to: ['view', 'value'] },
		{ id: 'l3', from: ['trim', 'media'], to: ['out', 'a'] }
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	const preview = page.locator('.svelte-flow__node[data-id="view"]').locator('.mv');
	await expect(preview.locator('video')).toBeVisible();
	await preview.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Open in Media Player' }).click();
	const header = page.getByRole('toolbar', { name: 'Media Player header' });
	await expect(header).toBeVisible();
	// A trim is played through its proxy, a second long (its sound's encoder padding a frame more).
	await expect(page.locator('.vc-video')).toHaveAttribute('data-src', /^\/api\/media\/proxies\//);
	await expect(page.locator('.vt-time')).toContainText(/\/ 00:00:01:0[01]$/);
});

/** Whether an image under `scope` with `src` like `pattern` has loaded a picture. */
const pictured = (page: Page, scope: string, pattern: string) =>
	page.locator(`${scope} img[src*="${pattern}"]`).first().evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0);

test('a video’s thumbnail is one of its frames, in the File Browser and a collection’s Thumbnails, which open and drag (F40e5)', async ({ page, request }) => {
	await put(request, 'red.mp4');
	const clips = await (await request.post('/api/projects', { data: { type: 'collection', name: 'Clips' } })).json();
	expect((await request.post(`/api/projects/${clips.id}/items`, { data: { paths: ['red.mp4'] } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.locator('label[data-tooltip="Thumbnails"]').click();
	await expect.poll(() => pictured(page, '.fb-thumb', '/api/media/thumbnail')).toBe(true);

	// A collection's files follow the Resource Manager's display: tiles with pictures, or rows.
	await page.getByRole('button', { name: 'Editor type: File Browser' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.getByRole('group', { name: 'Collections' }).getByRole('treeitem', { name: /Clips/ }).click();
	await expect.poll(() => pictured(page, '.cf-grid', '/api/media/thumbnail')).toBe(true);
	await page.locator('label[data-tooltip="List"]').click();
	await expect(page.locator('.cf-row')).toHaveText(/red\.mp4/);
	await expect(page.locator('.cf-grid')).toHaveCount(0);

	// Dragged as a File Browser's file, so a sequence takes it; double-clicked, it plays.
	// A real press and move, which the Resource Manager's box select mustn't take.
	await page.evaluate(() => {
		addEventListener('dragstart', (e) => ((window as unknown as { carried: string }).carried = e.dataTransfer?.getData('application/x-jig-files') ?? ''), { once: true });
	});
	const row = (await page.locator('.cf-row').boundingBox())!;
	await page.mouse.move(row.x + 20, row.y + row.height / 2);
	await page.mouse.down();
	await page.mouse.move(row.x + 60, row.y + row.height / 2 + 40, { steps: 8 });
	await expect(page.locator('.select-box')).toHaveCount(0);
	await page.mouse.up();
	const carried = await page.evaluate(() => (window as unknown as { carried?: string }).carried ?? '[]');
	expect(JSON.parse(carried)).toEqual([expect.stringMatching(/red\.mp4$/)]);
	await page.locator('.cf-row').dblclick();
	await expect(page.getByRole('toolbar', { name: 'Media Player header' })).toBeVisible();
});

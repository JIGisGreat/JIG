/* Playing Media (docs/nodes/media/recipes.md#playing-media): a Preview of Media plays the file as
   it is when the browser plays it, and a proxy the engine makes for the rest, its progress shown
   until it's ready. Where each is sent from is checked here; the engine's tests check the proxies.
   */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, openLayout, overCanvas, test } from './fixtures.ts';

/** A second of FFmpeg's test pattern with a tone, as `name`'s kind of file. */
function clip(name: string): Buffer {
	const dir = mkdtempSync(join(tmpdir(), 'jig-clip-'));
	try {
		const path = join(dir, name);
		execFileSync('ffmpeg', [
			...['-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=25:duration=1'],
			...['-f', 'lavfi', '-i', 'sine=duration=1', '-shortest'],
			...['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', path]
		]);
		return readFileSync(path);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
}

test('a Preview of Media plays a file as it is, or a proxy of the rest', async ({ page, request }) => {
	for (const name of ['clip.mp4', 'clip.mkv']) {
		expect((await request.put(`/api/files/raw?path=${name}`, { data: clip(name) })).ok()).toBe(true);
	}
	// Text Basics, the workflow the Layout opens, becomes: the MP4 into one Preview, the Matroska
	// file (which isn't played everywhere) trimmed into another.
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].nodes = [
		{ id: 'mp4', type: 'media.load', position: [-500, 0], values: { path: 'clip.mp4' }, properties: {} },
		{ id: 'mkv', type: 'media.load', position: [-500, 300], values: { path: 'clip.mkv' }, properties: {} },
		{ id: 'trim', type: 'media.trim', position: [-250, 300], values: { start: 0.2, end: 0.8 }, properties: {} },
		{ id: 'as_is', type: 'utility.preview', position: [-100, -100] },
		{ id: 'proxy', type: 'utility.preview', position: [0, 300] },
		{ id: 'out', type: 'core.group_output', position: [300, 0] }
	];
	// Previews show only what's evaluated, so both feed the Output.
	doc.groups[doc.root].interface.outputs = ['a', 'b'].map((id) => ({ id, name: id.toUpperCase(), type: 'media' }));
	doc.groups[doc.root].links = [
		{ id: 'l1', from: ['mp4', 'media'], to: ['as_is', 'value'] },
		{ id: 'l2', from: ['mkv', 'media'], to: ['trim', 'media'] },
		{ id: 'l3', from: ['trim', 'media'], to: ['proxy', 'value'] },
		{ id: 'l4', from: ['mp4', 'media'], to: ['out', 'a'] },
		{ id: 'l5', from: ['trim', 'media'], to: ['out', 'b'] }
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');

	const preview = (id: string) => page.locator(`.svelte-flow__node[data-id="${id}"]`).locator('.mv video');
	await expect(preview('as_is')).toHaveAttribute('src', /^\/api\/files\/raw\?path=.*clip\.mp4$/);
	await expect(preview('proxy')).toHaveAttribute('src', /^\/api\/media\/proxies\/[0-9a-f]{16}$/);
	const src = await preview('proxy').getAttribute('src');
	const proxy = await request.get(src ?? '', { headers: { range: 'bytes=0-15' } });
	expect(proxy.status()).toBe(206);
	expect(proxy.headers()['content-type']).toBe('video/mp4');
	if (process.env.JIG_SHOTS) await page.locator('.svelte-flow').first().screenshot({ path: `${process.env.JIG_SHOTS}/media-preview.png` });
});

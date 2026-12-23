/* The video measurement (F40): a 4K clip played in the Media Player, and a sequence of it, two
   strips on V1 and V2, played in the Video Sequencer: how many frames the clock got through, the
   frame times while it plays, and stepping frame by frame. */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { authorization, engineCall as call } from '../scratch-env.mjs';
import { act, fps, frames } from './timing.mjs';
import { switchArea } from './app.mjs';

const FILE = 'Video 4K.mp4';
const SEQUENCE = 'Video 4K.otio';
const RATE = 30;
const SECONDS = 10;
const PLAYED = 5000;

/** Ten seconds of a moving test pattern at 4K and 30 fps with a tone, H.264 in an MP4. */
function clip() {
	const dir = mkdtempSync(join(tmpdir(), 'jig-perf-clip-'));
	try {
		const path = join(dir, 'clip.mp4');
		execFileSync('ffmpeg', [
			...['-v', 'error', '-f', 'lavfi', '-i', `testsrc2=size=3840x2160:rate=${RATE}:duration=${SECONDS}`],
			...['-f', 'lavfi', '-i', `sine=duration=${SECONDS}`, '-shortest'],
			...['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', path]
		]);
		return readFileSync(path);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
}

/** The clip in the files folder, and a sequence of it on V1 and again on V2 a second later. */
export async function videoSeed(engine) {
	const res = await fetch(`${engine}/api/files/raw?path=${encodeURIComponent(FILE)}`, { method: 'PUT', headers: authorization(engine), body: clip() });
	if (!res.ok) throw new Error(`The clip's upload: ${res.status} ${await res.text()}`);
	await call(engine, 'POST', '/api/sequences', { file: SEQUENCE });
	await call(engine, 'POST', '/api/sequences/strips', { path: SEQUENCE, kind: 'file', source: FILE });
	await call(engine, 'POST', '/api/sequences/strips', { path: SEQUENCE, kind: 'file', source: FILE, channel: 2, frame: RATE });
	return `a 4K clip, ${FILE}, and a sequence of it on two channels, ${SEQUENCE}`;
}

/** Play for `PLAYED` ms with Space, the frame times printed; then how far the clock got, and
    the browser's own count of frames its video elements dropped. */
async function played(page, name, frame) {
	const from = await frame();
	const dropped = () => page.evaluate(() => [...document.querySelectorAll('video')].reduce((n, v) => n + v.getVideoPlaybackQuality().droppedVideoFrames, 0));
	const before = await dropped();
	await fps(page, name, async () => {
		await page.keyboard.press('Space');
		await page.waitForTimeout(PLAYED);
		await page.keyboard.press('Space');
	});
	const moved = (await frame()) - from;
	const expected = Math.round((PLAYED / 1000) * RATE);
	console.log(`  ${''.padEnd(44)} played ${moved} frames of about ${expected}   the browser dropped ${(await dropped()) - before}`);
}

async function stepped(page, name) {
	await fps(page, name, async () => {
		for (let i = 0; i < 30; i++) {
			await page.keyboard.press('ArrowRight');
			await frames(page);
		}
	});
}

/** What draws WebGL: the GPU's name, or SwiftShader's when it's drawn in software. */
const renderer = (page) =>
	page.evaluate(() => {
		const gl = document.createElement('canvas').getContext('webgl2');
		const info = gl?.getExtension('WEBGL_debug_renderer_info');
		return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'no WebGL';
	});

export async function video({ page }) {
	const gl = await renderer(page);
	console.log(`  WebGL drawn by ${gl}${/swiftshader/i.test(gl) ? ', in software: --gpu for the GPU' : ''}`);
	await switchArea(page, 'Node Editor', 'File Browser');
	await act(page, 'open a 4K clip in the Media Player', async () => {
		await page.getByRole('option', { name: FILE }).dblclick();
		await page.locator('.vc-canvas').waitFor();
	});
	const slider = page.getByRole('slider', { name: 'Frame' });
	await page.locator('.vc').hover();
	await page.keyboard.press('Shift+ArrowLeft');
	await played(page, 'play it 5 s (Space)', async () => Number(await slider.getAttribute('aria-valuenow')));
	await stepped(page, 'step it 30 frames (Right)');

	await switchArea(page, 'Media Player', 'File Browser');
	await act(page, 'open its sequence in the Video Sequencer', async () => {
		await page.getByRole('option', { name: SEQUENCE }).dblclick();
		await page.getByRole('button', { name: `Movie strip ${FILE}` }).first().waitFor();
		await page.locator('.sp-canvas').waitFor();
	});
	await page.locator('.st').hover();
	const frame = page.locator('.st .tl-frame');
	await played(page, 'play two 4K strips 5 s (Space)', async () => Number(await frame.textContent()));
	await stepped(page, 'step them 30 frames (Right)');
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Video Sequencer', 'Node Editor'));
}

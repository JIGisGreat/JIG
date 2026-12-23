/* The Video Sequencer (docs/editors/sequencer.md): a sequence opened from the File Browser, its
   movie in V1 and its sound in A1 drawn, the sound's waveform too, its Preview drawn from the
   clip, cut at the playhead with K and undone, a strip dragged along, a file dropped from a File
   Browser added, the toolbar's Blade, the Preview's zoom and its scopes, a Media Player's
   clip added trimmed to its In and Out, the channels made taller to show a movie's thumbnails, and
   a MIDI file's strip drawn with its notes, and an undo refused once the file has changed since. */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

/** Two seconds of red at 25 fps with a tone. */
function clip(): Buffer {
	const dir = mkdtempSync(join(tmpdir(), 'jig-clip-'));
	try {
		const path = join(dir, 'red.mp4');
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

interface Info {
	frame_rate: number;
	strips: { id: string; kind: string; start: number; length: number; offset: number; track: string }[];
}

const info = async (request: APIRequestContext): Promise<Info> => (await request.get('/api/sequences/info?path=cut.otio')).json();

/** The Preview's pixel at its centre. */
async function centre(page: Page): Promise<number[]> {
	return page.locator('.sp-canvas').evaluate((c: HTMLCanvasElement) => [...c.getContext('2d')!.getImageData(c.width / 2, c.height / 2, 1, 1).data]);
}

async function made(request: APIRequestContext): Promise<void> {
	expect((await request.put('/api/files/raw?path=red.mp4', { data: clip() })).ok()).toBe(true);
	expect((await request.post('/api/sequences', { data: { file: 'cut.otio' } })).ok()).toBe(true);
	expect((await request.post('/api/sequences/strips', { data: { path: 'cut.otio', kind: 'file', source: 'red.mp4' } })).ok()).toBe(true);
}

async function openFromFiles(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /cut\.otio/ }).dblclick();
	await expect(page.getByRole('toolbar', { name: 'Video Sequencer header' })).toBeVisible();
}

test('a sequence opens in a Video Sequencer, drawn, previewed, cut, undone and moved (F40d)', async ({ page, request }) => {
	await made(request);
	await openFromFiles(page);

	const movie = page.getByRole('button', { name: 'Movie strip red.mp4' });
	const sound = page.getByRole('button', { name: 'Sound strip red.mp4' });
	await expect(movie).toBeVisible();
	await expect(sound).toBeVisible();
	await expect(page.locator('.st-row[data-section="video"][data-channel="1"]').getByRole('button')).toHaveCount(1);
	await expect(page.locator('.st-row[data-section="audio"][data-channel="1"]').getByRole('button')).toHaveCount(1);

	// The sound strip draws its waveform, the tone's peaks from the engine's (F41e).
	const wave = sound.locator('canvas');
	await expect(wave).toBeVisible();
	const inked = () => wave.evaluate((c: HTMLCanvasElement) => c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data.filter((v, i) => i % 4 === 3 && v > 0).length);
	await expect.poll(inked).toBeGreaterThan(0);

	// The Preview draws the clip's red frame.
	await expect.poll(async () => (await centre(page))[0], { timeout: 15000 }).toBeGreaterThan(240);
	expect((await centre(page))[1]).toBeLessThan(20);

	// To frame 26, then K cuts the movie and its sound there; Ctrl+Z puts them back.
	await page.locator('.st').hover();
	for (let i = 0; i < 25; i++) await page.keyboard.press('ArrowRight');
	await expect(page.locator('.st .tl-frame')).toHaveText('26');
	await page.keyboard.press('k');
	await expect.poll(async () => (await info(request)).strips.length).toBe(4);
	await expect(page.getByRole('button', { name: 'Movie strip red.mp4' })).toHaveCount(2);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await info(request)).strips.length).toBe(2);
	await expect(page.getByRole('button', { name: 'Movie strip red.mp4' })).toHaveCount(1);

	// A drag moves the movie along, its sound with it.
	const box = (await movie.boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await page.mouse.down();
	await page.mouse.move(box.x + box.width / 2 + 60, box.y + box.height / 2, { steps: 6 });
	await page.mouse.up();
	await expect.poll(async () => (await info(request)).strips.map((s) => s.start)).not.toEqual([0, 0]);
	const after = await info(request);
	expect(after.strips[0].start).toBe(after.strips[1].start);
	expect(after.strips[0].start).toBeGreaterThan(0);
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/sequencer.png` });
});

test('an undo is refused once the file has changed since, the other change kept (H97)', async ({ page, request }) => {
	await made(request);
	await openFromFiles(page);
	await expect(page.getByRole('button', { name: 'Movie strip red.mp4' })).toBeVisible();
	await page.locator('.st').hover();
	for (let i = 0; i < 25; i++) await page.keyboard.press('ArrowRight');
	await page.keyboard.press('k');
	await expect.poll(async () => (await info(request)).strips.length).toBe(4);
	// As a node would: a marker added to the file, not by the editor.
	expect((await request.post('/api/sequences/markers', { data: { path: 'cut.otio', frame: 10 } })).ok()).toBe(true);
	await page.keyboard.press('Control+z');
	await expect(page.locator('.toast-message', { hasText: /Couldn.t undo “Split”: “cut\.otio” has been changed since/ })).toBeVisible();
	const now = (await (await request.get('/api/sequences/info?path=cut.otio')).json()) as Info & { markers: unknown[] };
	expect(now.strips.length).toBe(4);
	expect(now.markers.length).toBe(1);
});

test('Ctrl+middle-drag makes the channels taller, a movie showing its frames, and Home fits them (F41e3)', async ({ page, request }) => {
	await made(request);
	await openFromFiles(page);
	const movie = page.getByRole('button', { name: 'Movie strip red.mp4' });
	await expect(movie).toBeVisible();
	const row = page.locator('.st-row[data-section="video"][data-channel="1"]');
	const tall = async () => (await row.boundingBox())!.height;
	const before = await tall();
	await expect(movie.locator('img')).toHaveCount(0);

	// Up is taller: past 2.5 rem the movie shows its red frames, drawn by the engine.
	const lane = (await page.locator('.st-row[data-section="video"][data-channel="3"] .st-lane').boundingBox())!;
	await page.mouse.move(lane.x + 40, lane.y + lane.height / 2);
	await page.keyboard.down('Control');
	await page.mouse.down({ button: 'middle' });
	await page.mouse.move(lane.x + 40, lane.y + lane.height / 2 - 100, { steps: 5 });
	await page.mouse.up({ button: 'middle' });
	await page.keyboard.up('Control');
	await expect.poll(tall).toBeGreaterThan(before * 1.8);
	const frame = movie.locator('img').first();
	await expect.poll(() => frame.evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth)).toBeGreaterThan(0);
	const red = await frame.evaluate((i: HTMLImageElement) => {
		const c = document.createElement('canvas');
		c.width = i.naturalWidth;
		c.height = i.naturalHeight;
		const ctx = c.getContext('2d')!;
		ctx.drawImage(i, 0, 0);
		return [...ctx.getImageData(c.width / 2, c.height / 2, 1, 1).data];
	});
	expect(red[0]).toBeGreaterThan(200);
	expect(red[2]).toBeLessThan(60);

	// Home: the one channel used in each section as tall as fits, at most 8 rem.
	await page.locator('.st').hover();
	await page.keyboard.press('Home');
	const height = async (which: string) => (await page.locator(`.st-section.is-${which}`).boundingBox())!.height;
	const fits = Math.min(await height('video'), await height('audio'), 128);
	await expect.poll(async () => Math.abs((await tall()) - fits)).toBeLessThan(1);
});

/** A MIDI file of one track: C4, E4 and G4 a beat each, at 480 ticks a beat. */
function tune(): Buffer {
	const events: number[] = [];
	for (const pitch of [60, 64, 67]) events.push(0x00, 0x90, pitch, 100, 0x83, 0x60, 0x80, pitch, 0);
	events.push(0x00, 0xff, 0x2f, 0x00);
	const track = Buffer.from(events);
	const length = Buffer.alloc(4);
	length.writeUInt32BE(track.length);
	return Buffer.concat([Buffer.from('MThd\0\0\0\x06\0\0\0\x01\x01\xe0', 'latin1'), Buffer.from('MTrk'), length, track]);
}

test('a MIDI file is a sound strip drawn with its notes, played by the synth (F41f, F41g)', async ({ page, request }) => {
	await made(request);
	expect((await request.put('/api/files/raw?path=tune.mid', { data: tune() })).ok()).toBe(true);
	const added = await request.post('/api/sequences/strips', { data: { path: 'cut.otio', kind: 'file', source: 'tune.mid', frame: 0, channel: 2 } });
	expect(added.ok()).toBe(true);
	// Three beats at the sequence's 120 a minute: a second and a half, 37 frames at 25.
	expect((await info(request)).strips.find((s) => s.track === 'A2')?.length).toBe(37);
	// Asked for as soon as it's near the playhead, playing or not.
	const synth = page.waitForResponse((r) => r.url().includes('/api/media/synth') && r.url().includes('tempo=120'));
	await openFromFiles(page);

	const midi = page.getByRole('button', { name: 'Sound strip tune.mid' });
	await expect(midi).toBeVisible();
	const roll = midi.locator('canvas');
	await expect(roll).toBeVisible();
	const inked = () => roll.evaluate((c: HTMLCanvasElement) => c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data.filter((v, i) => i % 4 === 3 && v > 0).length);
	await expect.poll(inked).toBeGreaterThan(0);
	// Three notes rising: the first's bar lower than the last's.
	const rows = await roll.evaluate((c: HTMLCanvasElement) => {
		const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
		const inkAt = (x: number) => { for (let y = 0; y < c.height; y++) if (d[(y * c.width + x) * 4 + 3] > 0) return y; return -1; };
		return [inkAt(Math.floor(c.width * 0.1)), inkAt(Math.floor(c.width * 0.9))];
	});
	expect(rows[0]).toBeGreaterThan(rows[1]);

	// It's heard through the synth's WAV of it at the sequence's Tempo, played as a sound file is.
	await page.locator('.st').hover();
	await page.keyboard.press('Space');
	const played = (await (await synth).json()).path as string;
	expect(played).toMatch(/\.wav$/);
	// Outside the files folder, so its address carries the page's key too.
	await expect(page.locator(`.os-media audio[src^="/api/files/raw?path=${encodeURIComponent(played)}"]`)).toBeAttached();
	await expect(page.locator('.st .tl-frame')).not.toHaveText('1');
	await page.keyboard.press('Space');
});

test('a file dropped from a File Browser is added where it lands (F40d)', async ({ page, request }) => {
	await made(request);
	await openFromFiles(page);
	// A File Browser beside it, by splitting the area.
	await page.keyboard.press('Escape');
	const lane = page.locator('.st-row[data-section="video"][data-channel="2"] .st-lane');
	const files = JSON.stringify([`${(await (await request.get('/api/files/places')).json()).files}/red.mp4`]);
	await lane.dispatchEvent('drop', {
		dataTransfer: await page.evaluateHandle((paths) => {
			const dt = new DataTransfer();
			dt.setData('application/x-jig-files', paths);
			return dt;
		}, files),
		clientX: (await lane.boundingBox())!.x + 200,
		clientY: (await lane.boundingBox())!.y + 5
	});
	await expect.poll(async () => (await info(request)).strips.length).toBe(4);
	const tracks = (await info(request)).strips.map((s) => s.track).sort();
	expect(tracks).toEqual(['A1', 'A2', 'V1', 'V2']);
});

test('a picture the browser can’t open is shown through the engine’s still of it (F40e1)', async ({ page, request }) => {
	const dir = mkdtempSync(join(tmpdir(), 'jig-tiff-'));
	try {
		const path = join(dir, 'blue.tiff');
		execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=blue:size=320x240', '-frames:v', '1', path]);
		expect((await request.put('/api/files/raw?path=blue.tiff', { data: readFileSync(path) })).ok()).toBe(true);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
	expect((await request.post('/api/sequences', { data: { file: 'cut.otio' } })).ok()).toBe(true);
	expect((await request.post('/api/sequences/strips', { data: { path: 'cut.otio', kind: 'file', source: 'blue.tiff' } })).ok()).toBe(true);
	await openFromFiles(page);
	await expect(page.getByRole('button', { name: /Image strip blue\.tiff/ })).toBeVisible();
	await expect.poll(async () => (await centre(page))[2], { timeout: 15000 }).toBeGreaterThan(240);
	expect((await centre(page))[0]).toBeLessThan(20);
});

test('the toolbar’s Blade cuts a strip where it’s clicked, the Preview zooms, and its scopes show (F40e2)', async ({ page, request }) => {
	await made(request);
	await openFromFiles(page);
	await expect.poll(async () => (await centre(page))[0], { timeout: 15000 }).toBeGreaterThan(240);

	// Blade: a click on the movie cuts it and its sound there; Ctrl+Z puts them back.
	const toolbar = page.getByRole('complementary', { name: 'Video Sequencer toolbar' });
	await toolbar.getByRole('button', { name: 'Blade' }).click();
	const movie = page.getByRole('button', { name: 'Movie strip red.mp4' });
	const box = (await movie.boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await expect(page.locator('.st-blade')).toBeVisible();
	await page.mouse.down();
	await page.mouse.up();
	await expect.poll(async () => (await info(request)).strips.length).toBe(4);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await info(request)).strips.length).toBe(2);
	await toolbar.getByRole('button', { name: 'Select' }).click();
	// Its buttons are the Strip menu's: Delete greyed with nothing selected.
	await expect(toolbar.getByRole('button', { name: 'Delete' })).toBeDisabled();

	// The Preview: the wheel zooms about the pointer, Home fits it again.
	const canvas = page.locator('.sp-canvas');
	const fitted = (await canvas.boundingBox())!.width;
	await page.locator('.sp').hover();
	await page.mouse.wheel(0, -100);
	await page.mouse.wheel(0, -100);
	await expect.poll(async () => (await canvas.boundingBox())!.width).toBeGreaterThan(fitted * 1.4);
	await page.keyboard.press('Home');
	await expect.poll(async () => Math.round((await canvas.boundingBox())!.width)).toBe(Math.round(fitted));

	// The sidebar's Scopes read the Preview.
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Scopes' }).click();
	await expect(sidebar.getByRole('img', { name: /Histogram/ })).toBeVisible();
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/sequencer-tools.png` });

	// Mute and Link turn to their undoing: the movie and its sound are linked, then muted.
	await movie.click();
	await expect(toolbar.getByRole('button', { name: 'Unlink', exact: true })).toBeVisible();
	await toolbar.getByRole('button', { name: 'Mute', exact: true }).click();
	await expect.poll(async () => (await info(request)).strips.every((s: { mute: boolean }) => s.mute)).toBe(true);
	await toolbar.getByRole('button', { name: 'Unmute', exact: true }).click();
	await expect.poll(async () => (await info(request)).strips.some((s: { mute: boolean }) => s.mute)).toBe(false);
	await expect(toolbar.getByRole('button', { name: 'Mute', exact: true })).toBeVisible();
});

test('a Media Player’s clip is added to a sequence trimmed to its In and Out (F40e4)', async ({ page, request }) => {
	await made(request);
	await openFromFiles(page);
	// A Media Player below, showing the clip, dropped on it as from a File Browser.
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Media Player', exact: true }).click();
	const red = JSON.stringify([`${(await (await request.get('/api/files/places')).json()).files}/red.mp4`]);
	const dropped = (paths: string) => page.evaluateHandle((p) => {
		const dt = new DataTransfer();
		dt.setData('application/x-jig-files', p);
		return dt;
	}, paths);
	await page.locator('.vp').dispatchEvent('drop', { dataTransfer: await dropped(red) });
	const frame = page.getByRole('slider', { name: 'Frame' }).last();
	await expect(frame).toHaveAttribute('aria-valuemax', '50');

	// In at frame 11, Out at frame 30: twenty frames, bracketed on the scrub bar.
	await page.locator('.vc').hover();
	for (let i = 0; i < 10; i++) await page.keyboard.press('ArrowRight');
	await expect(frame).toHaveAttribute('aria-valuenow', '11');
	await page.keyboard.press('i');
	for (let i = 0; i < 19; i++) await page.keyboard.press('ArrowRight');
	await page.keyboard.press('o');
	await expect(page.locator('.sb-range')).toBeVisible();
	const clip = page.getByRole('button', { name: /^Clip, 20 frames/ });
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/clip-marks.png` });
	await page.keyboard.press('Shift+i');
	await expect(frame).toHaveAttribute('aria-valuenow', '11');
	// Jump to End and Start keep to them, and played, it loops between them.
	await page.keyboard.press('Shift+ArrowRight');
	await expect(frame).toHaveAttribute('aria-valuenow', '30');
	await page.keyboard.press('Shift+ArrowLeft');
	await expect(frame).toHaveAttribute('aria-valuenow', '11');
	await page.keyboard.press('Space');
	const seen: number[] = [];
	const deadline = Date.now() + 2500;
	while (Date.now() < deadline) seen.push(Number(await frame.getAttribute('aria-valuenow')));
	await page.keyboard.press('Space');
	expect(Math.max(...seen)).toBeLessThanOrEqual(31);
	expect(Math.min(...seen)).toBeGreaterThanOrEqual(11);
	expect(seen.some((f, i) => i > 0 && f < seen[i - 1])).toBe(true);
	await page.keyboard.press('Shift+i');

	// Dragged onto V2, it's a movie and its sound trimmed to them.
	const { frame_rate: rate } = await info(request);
	const dt = await page.evaluateHandle(() => new DataTransfer());
	await clip.dispatchEvent('dragstart', { dataTransfer: dt });
	const lane = page.locator('.st-row[data-section="video"][data-channel="2"] .st-lane');
	const box = (await lane.boundingBox())!;
	await lane.dispatchEvent('drop', { dataTransfer: dt, clientX: box.x + 200, clientY: box.y + 5 });
	await expect.poll(async () => (await info(request)).strips.length).toBe(4);
	const added = (await info(request)).strips.filter((s) => s.track.endsWith('2'));
	expect(added.map((s) => [s.offset, s.length])).toEqual([[Math.round(0.4 * rate), Math.round(1.2 * rate) - Math.round(0.4 * rate)], [Math.round(0.4 * rate), Math.round(1.2 * rate) - Math.round(0.4 * rate)]]);

	// Alt+X clears them; then pressed, the whole clip goes in at the Sequencer's playhead.
	await page.locator('.vc').hover();
	await page.keyboard.press('Alt+x');
	await expect(page.locator('.sb-range')).toHaveCount(0);
	await page.getByRole('button', { name: /^Clip, 50 frames/ }).click();
	await expect.poll(async () => (await info(request)).strips.length).toBe(6);
	expect((await info(request)).strips.filter((s) => s.offset === 0).length).toBe(4);
});

test('Sequence › Export writes a CMX 3600 list and says what it left out (F40g)', async ({ page, request }) => {
	await made(request);
	await openFromFiles(page);
	await page.getByRole('toolbar', { name: 'Video Sequencer header' }).getByRole('button', { name: 'Sequence', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Export', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'CMX 3600 EDL (.edl)…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Export Sequence' });
	await expect(dialog.getByRole('textbox', { name: 'File name' })).toHaveValue('cut.edl');
	await dialog.getByRole('button', { name: 'Export', exact: true }).click();
	// The clip's sound isn't in a CMX 3600 list of the picture, and that's said.
	await expect(page.locator('.toast-message', { hasText: '1 sound strip: JIG lists only the picture in CMX 3600' })).toBeVisible();
	const text = await (await request.get('/api/files/raw?path=cut.edl')).text();
	expect(text).toContain('001  red      V     C        00:00:00:00 00:00:02:00 00:00:00:00 00:00:02:00');
	// Read back by Load Sequence's endpoint, its file found.
	const media = await (await request.get('/api/sequences/media?path=cut.edl&frame_rate=25')).json();
	expect(media.sequence.strips.map((s: { kind: string }) => s.kind)).toEqual(['movie']);
});

test('a long sequence and a resized window raise no ResizeObserver loop error (QA-129)', async ({ page, request }) => {
	test.setTimeout(300_000);
	const loops: string[] = [];
	await page.addInitScript(() => {
		window.addEventListener('error', (e) => {
			if (/ResizeObserver loop/.test(e.message)) (window as unknown as { __loops: string[] }).__loops = [...((window as unknown as { __loops?: string[] }).__loops ?? []), e.message];
		});
	});
	await made(request);
	for (let i = 0; i < 299; i++) {
		const r = await request.post('/api/sequences/strips', { data: { path: 'cut.otio', kind: 'file', source: 'red.mp4', frame: i * 50, channel: 1 + (i % 6) } });
		expect(r.ok()).toBe(true);
	}
	await openFromFiles(page);
	await expect(page.locator('.sp-canvas')).toBeVisible();
	// The Preview and Info fill and refit as the window changes size.
	for (const [w, h] of [[1000, 700], [1400, 850], [900, 900]]) {
		await page.setViewportSize({ width: w, height: h });
		await page.waitForTimeout(150);
	}
	loops.push(...((await page.evaluate(() => (window as unknown as { __loops?: string[] }).__loops)) ?? []));
	expect(loops, 'ResizeObserver loop errors').toEqual([]);
});

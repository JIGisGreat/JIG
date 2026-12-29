/* A workflow's Play Media (docs/architecture/operations/window.md#play-media): its sound played in
   the window that asked, the status bar saying what's playing and stopping it, a new one in place
   of the last, a proxy of a recipe's sound waited for, Do Not Disturb letting it play, a voice
   note stopping it, a phone's bar for it and Mute holding it back; and an automation's in the
   window used last. What the page plays is counted by spying on `<audio>`'s play and pause, since
   a headless browser may hear nothing. */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { expect, openLayout, squareIcons, test } from './fixtures.ts';
import { PHONE } from './phone-size.ts';

/** `seconds` of a tone, as `name`'s kind of file. */
function tone(name: string, seconds: number): Buffer {
	const dir = mkdtempSync(join(tmpdir(), 'jig-tone-'));
	try {
		const path = join(dir, name);
		execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', `sine=duration=${seconds}`, path]);
		return readFileSync(path);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
}

/** What the page's `<audio>` elements were asked: each play's address, and how many paused. */
const asked = (page: Page) => page.evaluate(() => (window as unknown as { asked: { played: string[]; paused: number } }).asked);

/** Count what the page's `<audio>` elements are asked, from its first script on. */
const spy = (page: Page) =>
	page.addInitScript(() => {
		const w = window as unknown as { asked: { played: string[]; paused: number } };
		w.asked = { played: [], paused: 0 };
		const { play, pause } = HTMLMediaElement.prototype;
		HTMLMediaElement.prototype.play = function () {
			w.asked.played.push(this.src);
			return play.call(this);
		};
		HTMLMediaElement.prototype.pause = function () {
			w.asked.paused++;
			return pause.call(this);
		};
	});

test('an automation’s Play Media plays only in the window used most recently (Q-6)', async ({ page, request }) => {
	expect((await request.put('/api/files/raw?path=brief.wav', { data: tone('brief.wav', 30) })).ok()).toBe(true);
	const other = await page.context().newPage();
	await squareIcons(other);
	for (const p of [page, other]) {
		await spy(p);
		await openLayout(p);
		await p.locator('.sb').click({ position: { x: 5, y: 5 } });
	}
	// From no window, as an automation's run: the one opened last plays it, the other doesn't.
	const play = async () => {
		const res = await request.post('/api/media/play', { data: { media: 'brief.wav' } });
		expect(await res.json()).toMatchObject({ heard: true });
	};
	await play();
	await expect(other.locator('.sb-media')).toHaveText('Playing “brief.wav”');
	await other.locator('.sb-media').click();
	await page.waitForTimeout(300);
	await expect(page.locator('.sb-media')).toHaveCount(0);
	// Focusing the first makes it the one.
	await page.evaluate(() => window.dispatchEvent(new Event('focus')));
	await expect.poll(async () => {
		await play();
		const shown = await page.locator('.sb-media').count();
		if (!shown) await other.locator('.sb-media').click();
		return shown;
	}).toBe(1);
	await expect(other.locator('.sb-media')).toHaveCount(0);
	await other.close();
});

test('Play Media plays in the window, shown and stopped in the status bar, one at a time', async ({ page, request }) => {
	for (const name of ['first.wav', 'second.wav']) {
		expect((await request.put(`/api/files/raw?path=${name}`, { data: tone(name, 30) })).ok()).toBe(true);
	}
	await spy(page);
	const socket = page.waitForEvent('websocket', (ws) => ws.url().includes('/api/events'));
	await openLayout(page);
	const client = new URL((await socket).url()).searchParams.get('client') ?? '';
	// A click first: the browser plays nothing in a tab before one.
	await page.locator('.sb').click({ position: { x: 5, y: 5 } });
	const play = (media: unknown) =>
		page.evaluate(
			async ({ media, client }) =>
				(await fetch('/api/media/play', { method: 'POST', headers: { 'content-type': 'application/json', 'x-jig-client': client }, body: JSON.stringify({ media }) })).status,
			{ media, client }
		);
	const line = page.locator('.sb-media');

	expect(await play('first.wav')).toBe(200);
	await expect(line).toHaveText('Playing “first.wav”');
	await expect.poll(async () => (await asked(page)).played).toEqual([expect.stringMatching(/\/api\/files\/raw\?path=.*first\.wav$/)]);

	// The next takes its place.
	expect(await play('second.wav')).toBe(200);
	await expect(line).toHaveText('Playing “second.wav”');
	await expect(line).toHaveCount(1);
	expect((await asked(page)).paused).toBe(1);

	// Clicking it stops it.
	await line.click();
	await expect(line).toHaveCount(0);
	expect((await asked(page)).paused).toBe(2);

	// A recipe with steps plays a proxy of its sound alone, made first.
	expect(await play({ source: 'first.wav', steps: [{ op: 'trim', start: 1, end: 20 }] })).toBe(200);
	await expect(line).toHaveText('Playing “first.wav”');
	await expect.poll(async () => (await asked(page)).played.at(-1)).toMatch(/\/api\/media\/proxies\/[0-9a-f]{16}$/);
	await line.click();

	// Do Not Disturb lets it play: it's played on purpose.
	await page.getByRole('button', { name: 'Notifications', exact: true }).click();
	await page.locator('.tp').getByText('Do Not Disturb').click();
	expect(await play('second.wav')).toBe(200);
	await expect(line).toHaveText('Playing “second.wav”');
	await page.locator('.tp').getByText('Do Not Disturb').click();
	await page.keyboard.press('Escape');
	await line.click();

	// A voice note stops it, as the microphone would hear it.
	expect((await request.put('/api/models/defaults/speech', { data: { model: 'whisper-small.safetensors' } })).ok()).toBe(true);
	await page.route((url) => url.pathname === '/api/speech/dictate', (route) => route.fulfill({ json: { text: '', language: 'en' } }));
	await page.route((url) => url.pathname === '/api/speech/note', (route) => route.fulfill({ json: { sound: 'Voice Notes/Voice note.m4a', text: '' } }));
	expect(await play('second.wav')).toBe(200);
	await expect(line).toHaveText('Playing “second.wav”');
	await page.getByRole('button', { name: 'Record Voice Note' }).click();
	await expect(line).toHaveCount(0);
	const recording = page.getByRole('button', { name: /Voice note \d/ });
	await recording.click();
	await expect(page.getByRole('button', { name: 'Record Voice Note' })).toBeVisible();

	// On a phone, with no status bar, a bar above the tab bar shows it, and a tap stops it (QA-3).
	const size = page.viewportSize();
	await page.setViewportSize(PHONE);
	await expect(page.getByRole('tablist', { name: 'Places' })).toBeVisible();
	const bar = page.locator('.phw-media');
	const paused = (await asked(page)).paused;
	expect(await play('second.wav')).toBe(200);
	await expect(bar).toHaveText('Playing “second.wav”');
	await bar.click();
	await expect(bar).toHaveCount(0);
	expect((await asked(page)).paused).toBeGreaterThan(paused);
	if (size) await page.setViewportSize(size);
	await expect(page.getByRole('tablist', { name: 'Places' })).toHaveCount(0);

	// Mute holds it back.
	await page.getByRole('button', { name: 'Volume', exact: true }).click();
	const volumes = page.getByRole('dialog', { name: 'Volume' });
	await volumes.getByRole('button', { name: 'Mute', exact: true }).click();
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).interface?.sounds?.mute).toBe(true);
	const before = (await asked(page)).played.length;
	const muted = await page.evaluate(
		async (client) => (await fetch('/api/media/play', { method: 'POST', headers: { 'content-type': 'application/json', 'x-jig-client': client }, body: JSON.stringify({ media: 'first.wav' }) })).json(),
		client
	);
	// Not heard, and the window says why (QA-8).
	expect(muted.heard).toBe(false);
	await expect(page.getByText('“first.wav” wasn’t played: sound is muted').first()).toBeVisible();
	await expect(line).toHaveCount(0);
	expect((await asked(page)).played.length).toBe(before);
});

/* A workflow's Play Media (docs/architecture/operations/window.md#play-media): its sound played in
   the window that asked, the status bar saying what's playing and stopping it, a new one in place
   of the last, a proxy of a recipe's sound waited for, Do Not Disturb letting it play, a voice
   note stopping it and Mute holding it back. What the page plays is counted by spying on `<audio>`'s play and pause, since
   a headless browser may hear nothing. */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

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

test('Play Media plays in the window, shown and stopped in the status bar, one at a time', async ({ page, request }) => {
	for (const name of ['first.wav', 'second.wav']) {
		expect((await request.put(`/api/files/raw?path=${name}`, { data: tone(name, 30) })).ok()).toBe(true);
	}
	await page.addInitScript(() => {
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

	// Mute holds it back.
	await page.getByRole('button', { name: 'Volume', exact: true }).click();
	const volumes = page.getByRole('dialog', { name: 'Volume' });
	await volumes.getByRole('button', { name: 'Mute', exact: true }).click();
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).interface?.sounds?.mute).toBe(true);
	const before = (await asked(page)).played.length;
	expect(await play('first.wav')).toBe(200);
	await page.waitForTimeout(500);
	await expect(line).toHaveCount(0);
	expect((await asked(page)).played.length).toBe(before);
});

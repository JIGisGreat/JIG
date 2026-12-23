/* The Timeline (docs/editors/timeline.md): beside a Video Sequencer it shows the same sequence,
   Space in it plays the Sequencer's Preview too (one clock per sequence), M adds a marker that
   undoes, a marker dragged moves, and Ctrl+End ends the range at the playhead; its footer holds
   the transport, and a strip clicked in its overview is selected in the Sequencer; a marker that
   runs a workflow starts it as playback passes, and one changed elsewhere waits for Allow. */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test, undoable } from './fixtures.ts';

/** Two seconds of red at 25 fps. */
function clip(): Buffer {
	const dir = mkdtempSync(join(tmpdir(), 'jig-clip-'));
	try {
		const path = join(dir, 'red.mp4');
		execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'nullsrc=size=320x240:rate=25:duration=2,format=gbrp,geq=r=255:g=0:b=0', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', path]);
		return readFileSync(path);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
}

interface Info {
	end: number;
	markers: { id: string; name: string; frame: number }[];
}

const info = async (request: APIRequestContext): Promise<Info> => (await request.get('/api/sequences/info?path=beat.otio')).json();

async function opened(page: Page, request: APIRequestContext): Promise<void> {
	expect((await request.put('/api/files/raw?path=red.mp4', { data: clip() })).ok()).toBe(true);
	expect((await request.post('/api/sequences', { data: { file: 'beat.otio' } })).ok()).toBe(true);
	expect((await request.post('/api/sequences/strips', { data: { path: 'beat.otio', kind: 'file', source: 'red.mp4' } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /beat\.otio/ }).dblclick();
	await expect(page.getByRole('toolbar', { name: 'Video Sequencer header' })).toBeVisible();
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Timeline', exact: true }).click();
	await expect(page.getByRole('toolbar', { name: 'Timeline header' })).toBeVisible();
}

const sequencerFrame = (page: Page) => page.locator('.st .tl-frame');
const timelineFrame = (page: Page) => page.locator('.tlb .tl-frame');

test('a Timeline plays the Sequencer’s sequence with it, and its markers are added and moved (F40e)', async ({ page, request }) => {
	await opened(page, request);
	// It shows the sequence the Sequencer shows.
	await expect(page.getByRole('toolbar', { name: 'Timeline header' }).getByRole('textbox', { name: 'Sequence name' })).toHaveValue('beat');
	await expect(timelineFrame(page)).toHaveText('1');

	// Space over the Timeline plays the Sequencer too, one clock.
	await page.locator('.tlb-main').hover();
	await page.keyboard.press('Space');
	await expect.poll(async () => Number(await sequencerFrame(page).textContent()), { timeout: 5000 }).toBeGreaterThan(5);
	await page.keyboard.press('Space');
	const stopped = await timelineFrame(page).textContent();
	await expect(sequencerFrame(page)).toHaveText(stopped!);

	// To frame 11, then M adds a marker there, named as Blender names one; Ctrl+Z takes it away.
	await page.keyboard.press('Shift+ArrowLeft');
	await expect(sequencerFrame(page)).toHaveText('1');
	for (let i = 0; i < 10; i++) await page.keyboard.press('ArrowRight');
	await expect(sequencerFrame(page)).toHaveText('11');
	await page.keyboard.press('m');
	await expect.poll(async () => (await info(request)).markers.map((m) => [m.name, m.frame])).toEqual([['F_11', 10]]);
	await expect(page.getByRole('option', { name: /F_11/ })).toBeVisible();
	// The step is pushed once the engine has answered and the file's two states are kept, a moment
	// after the marker is there, so wait for it (Edit › Undo names it) before Ctrl+Z, and for the
	// redo it leaves before Ctrl+Shift+Z (H132).
	await undoable(page, 'Add Marker');
	await page.locator('.tlb-main').hover();
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await info(request)).markers.length).toBe(0);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: /^Redo Add Marker\b/ })).toBeVisible();
	await page.keyboard.press('Escape');
	await page.locator('.tlb-main').hover();
	await page.keyboard.press('Control+Shift+z');
	await expect.poll(async () => (await info(request)).markers.length).toBe(1);

	// A marker dragged along moves.
	const marker = page.getByRole('option', { name: /F_11/ });
	const box = (await marker.boundingBox())!;
	await page.mouse.move(box.x + 2, box.y + box.height / 2);
	await page.mouse.down();
	await page.mouse.move(box.x + 2 + 60, box.y + box.height / 2, { steps: 6 });
	await page.mouse.up();
	await expect.poll(async () => (await info(request)).markers[0].frame).toBeGreaterThan(10);

	// Ctrl+End ends the range at the playhead.
	await page.locator('.tlb-main').hover();
	await page.keyboard.press('Control+End');
	await expect.poll(async () => (await info(request)).end).toBe(11);
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/timeline.png` });
});

test('the Timeline’s footer holds the transport, and a strip clicked in its overview is selected in the Sequencer (F40e3)', async ({ page }) => {
	await opened(page, page.request);
	const footer = page.getByRole('toolbar', { name: 'Timeline footer' });
	await expect(footer.getByRole('button', { name: 'Play' })).toBeVisible();
	await expect(page.locator('.tlb .so-line').first()).toBeAttached();

	// To frame 11 by the footer's Frame, then a click on the movie's bar selects it in the Sequencer
	// and goes to its start.
	await footer.getByRole('slider', { name: 'Frame' }).focus();
	await page.keyboard.press('Enter');
	await footer.getByRole('textbox', { name: 'Frame' }).fill('11');
	await page.keyboard.press('Enter');
	await expect(sequencerFrame(page)).toHaveText('11');
	await page.locator('.so-strip.is-movie').click();
	await expect(sequencerFrame(page)).toHaveText('1');
	await expect(page.locator('.st-strip.is-selected')).toHaveCount(1);
	await expect(page.locator('.so-strip.is-selected')).toHaveCount(1);

	// View › Footer hides it.
	const header = page.getByRole('toolbar', { name: 'Timeline header' });
	await header.getByRole('button', { name: 'View' }).click();
	await page.getByRole('menuitem', { name: 'Footer' }).click();
	await expect(footer).toHaveCount(0);
});

test('a marker set to run a workflow starts it as playback passes it, and one from elsewhere waits for Allow (F40f)', async ({ page, request }) => {
	const wf = await (await request.get('/api/workflows/default-text-basics')).json();
	expect((await request.put('/api/workflows/cue', { data: { ...wf, id: 'cue', name: 'Cue' } })).ok()).toBe(true);
	await opened(page, request);
	const added = await request.post('/api/sequences/markers', { data: { path: 'beat.otio', name: 'Cue', frame: 5 } });
	const { marker } = (await added.json()) as { marker: string };
	const set = await request.patch('/api/sequences/markers', { data: { path: 'beat.otio', markers: [marker], changes: { run: { workflow: 'lib:cue:root', inputs: {} } } } });
	expect(set.ok(), await set.text()).toBe(true);

	// The sidebar's Run shows what it runs, and its row says it runs one.
	const row = page.getByRole('option', { name: /Cue/ });
	await expect(row.locator('svg')).toBeAttached();
	await row.click();
	await page.locator('.tlb-main').hover();
	await page.keyboard.press('n');
	await expect(page.getByLabel('Workflow to run')).toContainText('Cue');

	// Played from the start, passing frame 6 starts its run in the engine, once.
	const ran = page.waitForResponse((r) => r.url().endsWith('/api/sequences/markers/run'));
	await page.keyboard.press('Shift+ArrowLeft');
	await page.keyboard.press('Space');
	const answer = await ran;
	expect(answer.ok(), await answer.text()).toBe(true);
	expect(((await answer.json()) as { run: string }).run).toBeTruthy();
	await page.keyboard.press('Space');

	// Changed by hand, as a file from elsewhere: it doesn't run until it's allowed again.
	const text = await (await request.get('/api/files/raw?path=beat.otio')).text();
	const forged = text.replace(/"allowed": "[0-9a-f]+"/, `"allowed": "${'0'.repeat(64)}"`);
	expect((await request.put('/api/files/raw?path=beat.otio&overwrite=true', { data: forged })).ok()).toBe(true);
	await expect(page.getByText(/wasn.t set in this JIG/)).toBeVisible();
	await page.getByRole('button', { name: 'Allow', exact: true }).click();
	await expect.poll(async () => ((await info(request)).markers[0] as { allowed?: boolean }).allowed).toBe(true);
});

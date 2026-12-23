/* The Video Sequencer's own (E106, docs/editors/sequencer.md): its footer's transport plays a
   sequence with no Timeline, and a cross-dissolve is chosen with a click, changed in the sidebar,
   undone, and deleted with X. Colour strips, so it needs no FFmpeg. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

interface Info {
	strips: { id: string }[];
	transitions: { id: string; before: number; after: number; length: number }[];
}

const info = async (request: APIRequestContext): Promise<Info> => (await request.get('/api/sequences/info?path=fade.otio')).json();

/** Two colour strips of 50 frames meeting at frame 50, a cross-dissolve of 10 between them. */
async function made(request: APIRequestContext): Promise<void> {
	expect((await request.post('/api/sequences', { data: { file: 'fade.otio' } })).ok()).toBe(true);
	for (const colour of ['#ff0000', '#0000ff']) {
		const res = await request.post('/api/sequences/strips', { data: { path: 'fade.otio', kind: 'colour', colour, frame: -1, length: 50 } });
		expect(res.ok()).toBe(true);
	}
	const ids = (await info(request)).strips.map((s) => s.id);
	expect((await request.post('/api/sequences/transitions', { data: { path: 'fade.otio', strips: ids, length: 10 } })).ok()).toBe(true);
}

async function open(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /fade\.otio/ }).dblclick();
	await expect(page.getByRole('toolbar', { name: 'Video Sequencer header' })).toBeVisible();
}

test('the Video Sequencer plays from its own footer, and a cross-dissolve is chosen, changed and deleted (E106)', async ({ page, request }) => {
	await made(request);
	await open(page);
	const playhead = page.locator('.st .tl-frame');

	// The footer's transport plays and pauses, with no Timeline in the workspace.
	const footer = page.getByRole('toolbar', { name: 'Video Sequencer footer' });
	await footer.getByRole('button', { name: 'Play' }).click();
	await expect.poll(async () => Number(await playhead.textContent()), { timeout: 5000 }).toBeGreaterThan(5);
	await footer.getByRole('button', { name: 'Pause' }).click();
	await footer.getByRole('button', { name: /Jump to Start/ }).click();
	await expect(playhead).toHaveText('1');
	await footer.getByRole('button', { name: /Next Cut/ }).click();
	await expect(playhead).toHaveText('51');

	// A click on the dissolve chooses it, and the sidebar shows its fields.
	await page.locator('.st').hover();
	await page.keyboard.press('n');
	const grip = page.getByRole('button', { name: 'Cross-dissolve, 10 frames' });
	await grip.click();
	await expect(page.locator('.st-dissolve.is-selected')).toHaveCount(1);
	const sidebar = page.locator('.esb');
	const length = sidebar.getByRole('slider', { name: 'Length' });
	await expect(length).toHaveAttribute('aria-valuenow', '10');
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/sequencer-transition.png` });

	// Its Length typed: 20, centred on the cut; Ctrl+Z puts it back.
	await length.focus();
	await page.keyboard.press('Enter');
	await sidebar.getByRole('textbox', { name: 'Length' }).fill('20');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await info(request)).transitions.map((t) => [t.before, t.after])).toEqual([[10, 10]]);
	await page.locator('.st').hover();
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await info(request)).transitions.map((t) => t.length)).toEqual([10]);

	// One reaching past a strip is refused, and the file left as it was.
	await sidebar.getByRole('slider', { name: 'After the Cut' }).focus();
	await page.keyboard.press('Enter');
	await sidebar.getByRole('textbox', { name: 'After the Cut' }).fill('80');
	await page.keyboard.press('Enter');
	await expect(page.locator('.toast-message', { hasText: 'within both strips' })).toBeVisible();
	expect((await info(request)).transitions.map((t) => t.after)).toEqual([5]);

	// Choosing a strip puts it aside; chosen again, X deletes it and leaves both strips.
	await page.getByRole('button', { name: /Colour strip/ }).first().click();
	await expect(page.locator('.st-dissolve.is-selected')).toHaveCount(0);
	await grip.click();
	await page.locator('.st').hover();
	await page.keyboard.press('x');
	await expect.poll(async () => (await info(request)).transitions.length).toBe(0);
	expect((await info(request)).strips.length).toBe(2);
});

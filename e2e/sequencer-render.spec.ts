/* Render Video (docs/editors/sequencer.md#rendering-a-video): Ctrl+Alt+R over a Video Sequencer
   opens the dialog with the video beside the sequence, named after it; Render runs Essentials'
   Render Sequence, the file appears, and the notification opens it in a Media Player. Its
   Container menu leaves out what doesn't suit a sequence, and If Exists Overwrite writes over
   the file rather than numbering another. */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';

/** A second of FFmpeg's test pattern at 25 fps with a tone. */
function clip(): Buffer {
	const dir = mkdtempSync(join(tmpdir(), 'jig-clip-'));
	try {
		const path = join(dir, 'clip.mp4');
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

test('Ctrl+Alt+R renders a sequence to a video beside it, and it opens in a Media Player (E117)', async ({ page, request }) => {
	expect((await request.put('/api/files/raw?path=clip.mp4', { data: clip() })).ok()).toBe(true);
	expect((await request.post('/api/sequences', { data: { file: 'holiday.otio' } })).ok()).toBe(true);
	expect((await request.post('/api/sequences/strips', { data: { path: 'holiday.otio', kind: 'file', source: 'clip.mp4' } })).ok()).toBe(true);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /holiday\.otio/ }).dblclick();
	await expect(page.getByRole('button', { name: 'Movie strip clip.mp4' })).toBeVisible();

	await page.locator('.st').hover();
	await page.keyboard.press('Control+Alt+R');
	const dialog = page.getByRole('dialog', { name: 'Render “holiday.otio”' });
	await expect(dialog).toBeVisible();
	await expect(dialog.getByRole('textbox', { name: 'File Name' })).toHaveValue('holiday');
	await expect(dialog.getByRole('combobox', { name: 'Container' })).toContainText('MPEG-4');
	await dialog.getByRole('button', { name: 'Render' }).click();
	await expect(dialog).toBeHidden();

	await expect(page.getByText('Rendered “holiday.mp4”')).toBeVisible({ timeout: 30000 });
	const exists = async (path: string) => (await (await request.get(`/api/files/info?path=${path}`)).json()).exists;
	expect(await exists('holiday.mp4')).toBe(true);

	// Again: the files folder shown whole, the Container menu without what doesn't suit a
	// sequence, and If Exists Overwrite writing over the first rather than numbering a second.
	await page.locator('.st').hover();
	await page.keyboard.press('Control+Alt+R');
	await expect(dialog.getByRole('textbox', { name: 'Folder' })).toHaveValue(/files$/);
	await dialog.getByRole('combobox', { name: 'Container' }).click();
	await expect(page.getByRole('option', { name: 'Matroska' })).toBeVisible();
	await expect(page.getByRole('option', { name: 'Same as Source' })).toHaveCount(0);
	await expect(page.getByRole('option', { name: 'From File Name' })).toHaveCount(0);
	await page.getByRole('option', { name: 'MPEG-4' }).click();
	await expect(dialog.getByRole('combobox', { name: 'If Exists' })).toContainText('Number');
	await dialog.getByRole('combobox', { name: 'If Exists' }).click();
	await page.getByRole('option', { name: 'Overwrite' }).click();
	await dialog.getByRole('button', { name: 'Render' }).click();
	await expect(dialog).toBeHidden();
	const renders = async () => {
		const runs: { workflow: { name: string }; status: string }[] = (await (await request.get('/api/queue')).json()).runs;
		return runs.filter((r) => r.workflow.name === 'Render Sequence' && r.status === 'succeeded').length;
	};
	await expect.poll(renders, { timeout: 30000 }).toBe(2);
	expect(await exists('holiday.001.mp4')).toBe(false);

	await page.getByRole('button', { name: 'Open in Media Player' }).first().click();
	await expect(page.getByRole('toolbar', { name: 'Media Player header' })).toBeVisible();
});

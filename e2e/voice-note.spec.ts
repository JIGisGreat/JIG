/* A voice note seen as it records (docs/editors/file-browser/previews.md#voice-notes): Chromium's
   fake microphone, the pop-up's time, waveform and words as they're heard, then Stop saving it. The
   engine's dictation and its saving are answered here, as the suite has no Whisper. */

import { expect, test } from './fixtures.ts';

test('a voice note’s pop-up shows its time, waveform and words, and Stop saves it', async ({ page }) => {
	await page.request.put('/api/models/defaults/speech', { data: { model: 'whisper-small.safetensors' } });
	let pieces = 0;
	await page.route((url) => url.pathname === '/api/speech/dictate', (route) => route.fulfill({ json: { text: `piece ${++pieces}`, language: 'en' } }));
	let saved = 0;
	await page.route((url) => url.pathname === '/api/speech/note', (route) => {
		saved++;
		return route.fulfill({ json: { sound: 'Voice Notes/Voice note.m4a', text: 'Every word.' } });
	});
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Record Voice Note' }).click();

	const popup = page.getByRole('region', { name: 'Voice note' });
	await expect(popup).toContainText(/Voice note 0:0\d/);
	await expect(popup).toContainText('Voice Notes');
	// Its words as each piece comes back, and the microphone's sound drawn.
	await expect(popup).toContainText('piece 1', { timeout: 15_000 });
	const inked = await popup.locator('canvas').evaluate((c: HTMLCanvasElement) => {
		const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 3; i < d.length; i += 4) if (d[i]) n++;
		return n;
	});
	expect(inked).toBeGreaterThan(0);

	await popup.getByRole('button', { name: 'Stop' }).click();
	await expect(popup).toHaveCount(0);
	expect(saved).toBe(1);
});

test('a voice note’s pop-up hides, leaving the status bar’s', async ({ page }) => {
	await page.request.put('/api/models/defaults/speech', { data: { model: 'whisper-small.safetensors' } });
	await page.route((url) => url.pathname === '/api/speech/dictate', (route) => route.fulfill({ json: { text: '', language: 'en' } }));
	await page.route((url) => url.pathname === '/api/speech/note', (route) => route.fulfill({ json: { sound: 'Voice Notes/Voice note.m4a', text: '' } }));
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Record Voice Note' }).click();
	const popup = page.getByRole('region', { name: 'Voice note' });
	await popup.getByRole('button', { name: 'Hide' }).click();
	await expect(popup).toHaveCount(0);
	const bar = page.getByRole('group', { name: 'Status bar' }).getByRole('button', { name: /Voice note/ });
	await expect(bar).toBeVisible();
	await bar.click();
	await expect(bar).toHaveCount(0);
});

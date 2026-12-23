/* Dictation (docs/editors/window/status-bar.md#dictation): Chromium's fake microphone recorded, its
   pieces' words written as they come, then the whole's settled on stop, in the Chat's composer by
   its button and in the Text Editor by Ctrl+Shift+Space, one step of its undo. The engine's
   dictation is answered here, as the suite has no Whisper. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

/** A Speech model chosen, and the engine's dictation answered: a piece's words numbered, and
    once `stopped` is set, the whole's. Gives the languages it was asked for, in order. */
async function answerDictation(page: Page): Promise<{ asked: string[]; stop: () => void }> {
	await page.request.put('/api/models/defaults/speech', { data: { model: 'whisper-small.safetensors' } });
	let stopped = false;
	const asked: string[] = [];
	await page.route((url) => url.pathname === '/api/speech/dictate', async (route) => {
		const req = route.request();
		expect(req.postDataBuffer()?.subarray(0, 4).toString()).toBe('RIFF');
		asked.push(new URL(req.url()).searchParams.get('language') ?? '');
		const text = stopped ? 'The whole, settled.' : `piece ${asked.length}`;
		await route.fulfill({ json: { text, language: 'en' } });
	});
	return { asked, stop: () => (stopped = true) };
}

/** The Layout workspace's node editor made another editor type. */
async function editorType(page: Page, type: string) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: type, exact: true }).click();
}

test('the composer’s microphone writes the pieces as they come, then settles the whole where the caret was', async ({ page }) => {
	const dictate = await answerDictation(page);
	await editorType(page, 'Chat');
	const message = page.getByRole('textbox', { name: 'Message' });
	await message.fill('Note:');
	await page.getByRole('button', { name: 'Dictate', exact: true }).click();
	const stop = page.getByRole('button', { name: 'Stop Dictating' });
	await expect(stop).toBeVisible();
	await expect(page.getByRole('button', { name: 'Send' })).toBeDisabled();
	// A piece every four seconds or so, its words after what was there.
	await expect(message).toHaveValue(/^Note: piece 1/, { timeout: 15_000 });
	dictate.stop();
	await stop.click();
	await expect(message).toHaveValue('Note: The whole, settled.');
	await expect(page.getByRole('button', { name: 'Dictate', exact: true })).toBeEnabled();
	// The first piece's language told, the next in it, and the whole told afresh.
	expect(dictate.asked[0]).toBe('auto');
	expect(dictate.asked.at(-1)).toBe('auto');
});

test('Ctrl+Shift+Space dictates into a text at the caret, the settled words one step of its undo', async ({ page }) => {
	const dictate = await answerDictation(page);
	await page.request.put('/api/files/text', { data: { path: 'notes.txt', text: 'Hello\n', overwrite: true } });
	await editorType(page, 'Text Editor');
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /notes\.txt/ }).dblclick();
	const text = page.locator('.cm-content');
	await text.click();
	await page.keyboard.press('Control+End');
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('End');
	await page.keyboard.press('Control+Shift+Space');
	await expect(page.getByRole('group', { name: 'Status bar' }).getByRole('button', { name: /Dictating/ })).toBeVisible();
	await expect(text).toContainText('Hello piece 1', { timeout: 15_000 });
	// Typing waits while it listens.
	await page.keyboard.type('x');
	await expect(text).not.toContainText('x');
	dictate.stop();
	await page.keyboard.press('Control+Shift+Space');
	await expect(text).toHaveText('Hello The whole, settled.');
	await expect(page.getByRole('group', { name: 'Status bar' }).getByRole('button', { name: /Dictating/ })).toHaveCount(0);
	await page.keyboard.press('Control+z');
	await expect(text).toHaveText('Hello');
});

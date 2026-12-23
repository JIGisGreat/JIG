/* Presenting a Layout (docs/editors/layout-editor/pages.md#presenting): its pages a page at a time
   over the window, turned by keys and clicks, Esc stopping on the page it's at; and the presenter
   window, with the notes and the next page, following along and turning them too (F28g). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const text = (id: string, words: string) => ({ id, type: 'text', props: { text: s(words) }, box: { x: 20, y: 20, w: 600, h: 60 } });

test('presents a Layout’s pages, with the presenter window (F28g)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			type: 'layout', name: 'Talk', page: { w: 1280, h: 720 },
			pages: [
				{ components: [text('a', 'Hello {page} of {pages}')], notes: 'Say hello' },
				{ components: [text('b', 'Middle')], notes: 'The middle bit' },
				{ components: [text('c', 'Goodbye')] }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Talk' }).click();
	await expect(page.locator('.pc-page')).toBeVisible();

	// From the header, from the page shown: a page at a time, fitted to the window.
	const shown = page.getByTestId('presenting');
	await page.getByRole('button', { name: 'Present', exact: true }).click();
	await expect(shown.locator('.pp')).toHaveText('Hello 1 of 3');
	const box = await shown.locator('.fp').boundingBox();
	const view = page.viewportSize()!;
	expect(box!.width).toBeLessThan(view.width + 1);
	expect(box!.height).toBeLessThan(view.height + 1);
	expect(Math.min(view.width - box!.width, view.height - box!.height)).toBeLessThan(1);

	const full = () => page.evaluate(() => !!document.fullscreenElement);
	await expect.poll(full).toBe(true);
	await page.keyboard.press('ArrowRight');
	await expect(shown.locator('.pp')).toHaveText('Middle');
	await shown.click({ position: { x: view.width / 2, y: view.height / 2 } });
	await expect(shown.locator('.pp')).toHaveText('Goodbye');
	await page.keyboard.press('Space');
	await expect(shown.locator('.pp')).toHaveText('Goodbye');
	await page.keyboard.press('ArrowLeft');
	await expect(shown.locator('.pp')).toHaveText('Middle');
	// Keys go to it alone: T would have hidden the editor's toolbar.
	await page.keyboard.press('t');
	await page.keyboard.press('Escape');
	await expect(shown).toHaveCount(0);
	await expect(page.locator('.pc-page')).toContainText('Middle');
	await expect(page.getByRole('tree')).toHaveCount(1);

	// With notes: the presenter window shows the next page and the notes, and turns the pages.
	await page.getByRole('button', { name: 'View', exact: true }).first().click();
	const opened = page.waitForEvent('popup');
	await page.getByRole('menuitem', { name: 'Present with Notes' }).click();
	const notes = await opened;
	await expect(shown.locator('.pp')).toHaveText('Middle');
	await expect(notes.getByText('The middle bit')).toBeVisible();
	// The window took the click's leave to ask, so F asks for full screen, and leaving it so goes on.
	await page.keyboard.press('f');
	await expect.poll(full).toBe(true);
	await page.keyboard.press('f');
	await expect.poll(full).toBe(false);
	await expect(shown).toHaveCount(1);
	await expect(notes.locator('.pv-next .pp')).toHaveText('Goodbye');
	await expect(notes.getByText('Page 2 of 3')).toBeVisible();
	await notes.keyboard.press('ArrowLeft');
	await expect(shown.locator('.pp')).toHaveText('Hello 1 of 3');
	await expect(notes.getByText('Say hello')).toBeVisible();
	await page.keyboard.press('End');
	await expect(notes.getByText('This page has no notes.')).toBeVisible();
	await expect(notes.getByText('The end')).toBeVisible();
	const closed = notes.waitForEvent('close');
	await notes.getByRole('button', { name: 'Stop Presenting' }).click();
	await closed;
	await expect(shown).toHaveCount(0);
	await expect(page.locator('.pc-page')).toContainText('Goodbye');
});

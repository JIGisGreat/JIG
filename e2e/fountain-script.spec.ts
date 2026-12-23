/* A Fountain script's scene numbers and completion
   (docs/editors/text-editor/fountain.md#scene-numbers, #completion; E120, 3955): View › Number
   Scenes numbers Reading's scenes in both margins, a written number kept; Tab takes a character's
   name or a heading's part the script has, and with no list indents as before. */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const SCRIPT = ['INT. HOUSE - DAY', '', 'Brick walks in.', '', 'BRICK', 'Hello.', '', 'EXT. YARD - NIGHT #5#', '', 'STEEL', 'Hi.', '', 'BRICK', 'Again.', '', 'INT. HOUSE - DAY', '', 'They sit.', ''].join('\n');

async function openScript(page: Page): Promise<void> {
	await page.request.put('/api/files/text', { data: { path: 'brick.fountain', text: SCRIPT, overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /brick\.fountain/ }).dblclick();
	await expect(page.locator('.cm-fl')).toBeVisible();
}

test("Number Scenes numbers a script's scenes in Reading, keeping one written (3955)", async ({ page }) => {
	await openScript(page);
	await page.locator('.cm-fl-action').first().click();
	await page.keyboard.press('Control+e');
	const first = page.getByRole('region', { name: 'Reading' }).getByRole('group', { name: 'Page 1', exact: true });
	// Off: only the number written.
	await expect(first.locator('.sp-scene_number')).toHaveText(['5', '5']);
	await page.getByRole('toolbar', { name: 'Text Editor header' }).getByRole('button', { name: 'View' }).click();
	await page.getByRole('menuitem', { name: 'Number Scenes' }).click();
	await expect(first.locator('.sp-scene_number')).toHaveText(['1', '1', '5', '5', '6', '6']);
	// In both margins, beside the heading.
	const [left, heading, right] = await first.locator('.sp-line').first().evaluate((line) => [...line.children].map((c) => c.getBoundingClientRect().left));
	expect(left).toBeLessThan(heading);
	expect(right).toBeGreaterThan(heading);
});

test("Tab takes a character's name or a heading's part from the script, and indents with none offered (3955)", async ({ page }) => {
	await openScript(page);
	const list = page.locator('.cm-tooltip-autocomplete');
	const last = page.locator('.cm-line').last();
	await page.locator('.cm-fl-action').last().click();
	await page.keyboard.press('Control+End');
	// A cue: BRICK, used twice, before STEEL.
	await page.keyboard.type('\n\nB');
	await expect(list.getByRole('option')).toHaveText(['BRICK']);
	await page.keyboard.press('Tab');
	await expect(list).toHaveCount(0);
	await expect(last).toHaveText('BRICK');
	// A heading: its prefix, location and time.
	await page.keyboard.type('\nHm.\n\nINT');
	await expect(list.getByRole('option')).toHaveText(['INT.', 'INT./EXT.']);
	await page.keyboard.press('Tab');
	await page.keyboard.type('h');
	await expect(list.getByRole('option')).toHaveText(['HOUSE']);
	await page.keyboard.press('Tab');
	await page.keyboard.type(' - ');
	await expect(list.getByRole('option').first()).toHaveText('DAY');
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('Tab');
	await expect(last).toHaveText('INT. HOUSE - NIGHT');
	// With nothing offered, Tab indents as it did.
	await page.keyboard.type('\n\nThey');
	await expect(list).toHaveCount(0);
	await page.keyboard.press('Home');
	await page.keyboard.press('Tab');
	await expect(last).toHaveText(/^\s+They$/);
});

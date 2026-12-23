/* The window keeps its place (docs/editors/window/workspaces.md#areas, #workspaces, #status-bar):
   an area's scroll and view kept as its workspace is left and come back to, a workspace tab being
   renamed or given an icon kept in view when the tabs run off the screen, and the status bar's
   Voice Notes button. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, menu, openLayout, overCanvas, test } from './fixtures.ts';
import type { Locator, Page } from '@playwright/test';

const strip = (page: Page) => page.getByRole('tablist', { name: 'Workspaces' });

/** Back and forth: Home, then Layout again. */
async function leaveAndReturn(page: Page): Promise<void> {
	await page.getByRole('tab', { name: 'Home' }).click();
	await expect(page.locator('[data-area]').first()).toBeVisible();
	await page.getByRole('tab', { name: 'Layout', exact: true }).click();
}

/** Show `type` in place of the Layout workspace's node editor. */
async function showIn(page: Page, type: string): Promise<void> {
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: type, exact: true }).click();
}

/** Whether the tab is wholly inside the strip as it's scrolled. */
async function shownWhole(tab: Locator, s: Locator): Promise<boolean> {
	const [t, b] = [await tab.boundingBox(), await s.boundingBox()];
	return !!t && !!b && t.x >= b.x - 1 && t.x + t.width <= b.x + b.width + 1;
}

test('a long text keeps where it was scrolled when its workspace is left and come back to', async ({ page }) => {
	const lines = Array.from({ length: 5000 }, (_, i) => `Line ${i + 1} of a long text`).join('\n');
	await page.request.put('/api/files/text', { data: { path: 'long.txt', text: `${lines}\n`, overwrite: true } });
	await openLayout(page);
	await showIn(page, 'Text Editor');
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /long\.txt/ }).dblclick();
	const scroller = page.locator('.cm-scroller');
	await expect(page.locator('.cm-content')).toContainText('Line 1 of');

	// The caret's line stays drawn, out of view.
	const first = page.getByText('Line 1 of a long text', { exact: true });
	await scroller.evaluate((el) => (el.scrollTop = 60_000));
	await expect(first).not.toBeInViewport();
	const top = await scroller.evaluate((el) => el.scrollTop);
	expect(top).toBeGreaterThan(50_000);

	await leaveAndReturn(page);
	await expect(page.locator('.cm-content')).toBeVisible();
	await expect.poll(() => scroller.evaluate((el) => el.scrollTop)).toBeGreaterThan(top - 2);
	await expect(first).not.toBeInViewport();

	// Maximized, it's drawn again and kept too.
	await page.locator('.cm-content').hover();
	await page.keyboard.press('Control+Space');
	await expect(page.getByRole('button', { name: 'Back to Previous' })).toBeVisible();
	await expect.poll(() => scroller.evaluate((el) => el.scrollTop)).toBeGreaterThan(top - 2);
});

test('a list keeps where it was scrolled, and the node editor its view', async ({ page }) => {
	await openLayout(page);
	// The node editor's view, panned, is the area's own, kept with the layout.
	const viewport = page.locator('.svelte-flow__viewport');
	await overCanvas(page);
	await page.mouse.down({ button: 'middle' });
	await page.mouse.move(500, 300, { steps: 5 });
	await page.mouse.up({ button: 'middle' });
	const panned = await viewport.getAttribute('style');
	await leaveAndReturn(page);
	await expect(viewport).toHaveAttribute('style', panned!);

	// A File Browser of 400 files, scrolled down.
	const health = (await (await page.request.get('/api/health')).json()) as { paths: { files: string } };
	mkdirSync(health.paths.files, { recursive: true });
	for (let i = 0; i < 400; i++) writeFileSync(join(health.paths.files, `file ${String(i).padStart(3, '0')}.txt`), 'x');
	await showIn(page, 'File Browser');
	await expect(page.getByRole('option', { name: /file 000\.txt/ })).toBeVisible();
	const scrolled = async () => page.locator('[data-area]').first().evaluate((area) => {
		const all = [...area.querySelectorAll<HTMLElement>('*')].filter((el) => el.scrollHeight > el.clientHeight + 100);
		return Math.max(0, ...all.map((el) => el.scrollTop));
	});
	await page.locator('[data-area]').first().evaluate((area) => {
		for (const el of area.querySelectorAll<HTMLElement>('*')) if (el.scrollHeight > el.clientHeight + 100) el.scrollTop = 3000;
	});
	await expect(page.getByRole('option', { name: /file 000\.txt/ })).not.toBeInViewport();
	const at = await scrolled();
	expect(at).toBeGreaterThan(1000);
	await leaveAndReturn(page);
	// Listed whole again (only the rows in view are drawn), then scrolled back.
	await expect(page.locator('[role="option"][aria-setsize="400"]').first()).toBeAttached();
	await expect.poll(scrolled).toBe(at);
	await expect(page.getByRole('option', { name: /file 000\.txt/ })).not.toBeInViewport();
});

test('a workspace tab being renamed or given an icon stays in view when the tabs run off the screen', async ({ page }) => {
	await openLayout(page);
	for (let i = 0; i < 14; i++) {
		await page.getByRole('tab', { name: 'Layout', exact: true }).click({ button: 'right' });
		await page.getByRole('menuitem', { name: 'Duplicate' }).click();
	}
	const s = strip(page);
	await page.getByRole('tab', { name: 'Layout', exact: true }).click();
	await s.evaluate((el) => (el.scrollLeft = el.scrollWidth));
	expect(await s.evaluate((el) => el.scrollLeft)).toBeGreaterThan(200);
	const far = s.getByRole('tab').nth(-3);

	const before = await s.evaluate((el) => el.scrollLeft);

	// Renamed: the strip's children stay the same elements, the name field taking the tab's
	// place inside its slot, so the strip isn't rebuilt (Firefox lost its scroll so).
	await s.evaluate((el) => [...el.children].forEach((c) => ((c as HTMLElement).dataset.kept = '1')));
	await far.dblclick();
	const field = s.getByRole('textbox', { name: 'Workspace name' });
	await expect(field).toBeFocused();
	expect(await s.evaluate((el) => [...el.children].every((c) => (c as HTMLElement).dataset.kept === '1'))).toBe(true);
	expect(await s.evaluate((el) => el.scrollLeft)).toBeGreaterThan(before - 100);
	await expect.poll(() => shownWhole(field, s)).toBe(true);
	await page.keyboard.type('Far away');
	await page.keyboard.press('Enter');
	const renamed = s.getByRole('tab', { name: 'Far away' });
	await expect.poll(() => shownWhole(renamed, s)).toBe(true);
	expect(await s.evaluate((el) => [...el.children].every((c) => (c as HTMLElement).dataset.kept === '1'))).toBe(true);

	// Given an icon: the dialog's lock on the page changes nothing (the page never scrolls behind
	// the window), and the tab stays in view as the icon is picked and after.
	const overflow = () => page.evaluate(() => getComputedStyle(document.body).overflow);
	expect(await overflow()).toBe('hidden');
	await renamed.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Icon for “Far away”' });
	await expect(dialog).toBeVisible();
	expect(await overflow()).toBe('hidden');
	await expect.poll(() => shownWhole(renamed, s)).toBe(true);
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('rocket');
	await dialog.getByRole('option', { name: /rocket/ }).first().click();
	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect(renamed.locator('.tb-icon')).toHaveCount(1);
	expect(await overflow()).toBe('hidden');
	await expect.poll(() => shownWhole(renamed, s)).toBe(true);
});

test('the status bar’s Voice Notes button records one, its pop-up over it, and stops it', async ({ page }) => {
	await page.request.put('/api/models/defaults/speech', { data: { model: 'whisper-small.safetensors' } });
	await page.route((url) => url.pathname === '/api/speech/dictate', (route) => route.fulfill({ json: { text: '', language: 'en' } }));
	let saved = 0;
	await page.route((url) => url.pathname === '/api/speech/note', (route) => {
		saved++;
		return route.fulfill({ json: { sound: 'Voice Notes/Voice note.m4a', text: 'Words.' } });
	});
	await openLayout(page);
	const status = page.getByRole('group', { name: 'Status bar' });
	const button = status.getByRole('button', { name: 'Record Voice Note' });
	await expect(button).toBeVisible();
	await button.click();

	const popup = page.getByRole('region', { name: 'Voice note' });
	await expect(popup).toContainText(/Voice note 0:0\d/);
	const recording = status.getByRole('button', { name: /Voice note \d/ });
	const [p, b] = [await popup.boundingBox(), await recording.boundingBox()];
	expect(Math.abs(p!.x + p!.width / 2 - (b!.x + b!.width / 2))).toBeLessThan(p!.width / 2);
	expect(p!.y + p!.height).toBeLessThanOrEqual(b!.y + 1);

	await recording.click();
	await expect(popup).toHaveCount(0);
	await expect.poll(() => saved).toBe(1);
	await expect(button).toBeVisible();
});

test('the Voice Notes button is shown or hidden from the status bar’s right-click and Preferences', async ({ page, request }) => {
	await openLayout(page);
	const status = page.getByRole('group', { name: 'Status bar' });
	const button = status.getByRole('button', { name: 'Record Voice Note' });
	await expect(button).toBeVisible();

	await status.click({ button: 'right', position: { x: 5, y: 5 } });
	await page.getByRole('menuitem', { name: /Voice Notes/ }).click();
	await expect(button).toHaveCount(0);
	await expect.poll(async () => JSON.stringify(await (await request.get('/api/layout')).json())).toContain('"status_voice_note":false');

	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog');
	await prefs.getByRole('tab', { name: 'Interface', exact: true }).click();
	await prefs.getByRole('tab', { name: 'Window', exact: true }).click();
	await prefs.locator('label').filter({ has: page.getByRole('checkbox', { name: 'Voice Notes' }) }).click();
	await expect(button).toBeVisible();
});

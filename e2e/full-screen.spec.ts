/* The full-screen area (docs/editors/window/workspaces.md#full-screen) and the wall display
   (docs/editors/dashboard/wall-display.md). Headless Chromium has the Fullscreen API, so
   it's used as it is; the Screen Wake Lock is stood in for, as headless has no screen to keep. */

import { expect, openLayout, overCanvas, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const browserFull = (page: Page) => page.evaluate(() => !!document.fullscreenElement);

test('Ctrl+Alt+Space shows the area alone, full screen, and Esc returns', async ({ page }) => {
	await openLayout(page);
	const shown = await page.locator('[data-area]').count();
	expect(shown).toBeGreaterThan(1);
	await overCanvas(page);
	await page.keyboard.press('Control+Alt+Space');

	await expect(page.locator('[data-area]')).toHaveCount(1);
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toHaveCount(0);
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' })).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Show header' })).toHaveCount(0);
	await expect(page.locator('.sb-engine')).toHaveCount(0);
	await expect.poll(() => browserFull(page)).toBe(true);

	await page.keyboard.press('Escape');
	await expect(page.locator('[data-area]')).toHaveCount(shown);
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' })).toBeVisible();
	await expect.poll(() => browserFull(page)).toBe(false);
});

test('the Area menu shows it full screen, and the corner’s button and leaving the browser’s full screen return', async ({ page }) => {
	await openLayout(page);
	const shown = await page.locator('[data-area]').count();
	await page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Area', exact: true }).hover();
	await page.getByRole('menuitem', { name: /^Toggle Full Screen Area/ }).click();
	await expect(page.locator('[data-area]')).toHaveCount(1);
	await page.getByRole('button', { name: 'Back to Previous (Esc)' }).click();
	await expect(page.locator('[data-area]')).toHaveCount(shown);

	// The browser's own way out (its Esc, F11) returns too.
	await overCanvas(page);
	await page.keyboard.press('Control+Alt+Space');
	await expect.poll(() => browserFull(page)).toBe(true);
	await page.evaluate(() => document.exitFullscreen());
	await expect(page.locator('[data-area]')).toHaveCount(shown);
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toBeVisible();
});

test('/full/<dashboard> shows the dashboard alone, keeps the screen awake and stays signed in', async ({ page, request }) => {
	const board = await (await request.post('/api/dashboards', { data: { name: 'Hall Screen' } })).json();
	await page.addInitScript(() => {
		const w = window as unknown as { wakeLocks: number };
		w.wakeLocks = 0;
		Object.defineProperty(navigator, 'wakeLock', {
			value: {
				request: async () => {
					w.wakeLocks++;
					return { released: false, release: async () => undefined, addEventListener: () => undefined };
				}
			}
		});
	});
	await page.clock.install();
	await page.goto(`/full/${board.id}`);

	await expect(page.locator('[data-area="wall"]')).toBeVisible();
	await expect(page.getByText('Nothing on “Hall Screen” yet.')).toBeVisible();
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toHaveCount(0);
	await expect(page.getByRole('toolbar', { name: 'Dashboard header' })).toHaveCount(0);
	await expect(page).toHaveTitle('Hall Screen – JIG');
	await expect.poll(() => page.evaluate(() => (window as unknown as { wakeLocks: number }).wakeLocks)).toBe(1);

	// The corner's button puts the browser in full screen, as a page can't on loading.
	await page.getByRole('button', { name: 'Full Screen', exact: true }).click();
	await expect.poll(() => browserFull(page)).toBe(true);
	await page.getByRole('button', { name: 'Leave Full Screen' }).click();
	await expect.poll(() => browserFull(page)).toBe(false);

	// Once an hour it asks the engine, which notes the session's use.
	const asked = page.waitForRequest((r) => new URL(r.url()).pathname === '/api/account');
	await page.clock.fastForward('01:00:01');
	await asked;
});

test('a wall display is view-only: no Edit mode, and its sidebar changes nothing', async ({ page, request }) => {
	const board = await (await request.post('/api/dashboards', { data: { name: 'Lobby Screen' } })).json();
	await page.goto(`/full/${board.id}`);
	const wall = page.locator('[data-area="wall"]');
	await expect(page.getByText('Nothing on “Lobby Screen” yet.')).toBeVisible();
	await expect(wall.getByRole('button', { name: 'Edit', exact: true })).toHaveCount(0);

	// E doesn't turn Edit mode on: the empty dashboard's grid would show.
	await wall.hover();
	await page.keyboard.press('e');
	await expect(page.getByText('Nothing on “Lobby Screen” yet.')).toBeVisible();
	await expect(wall.locator('.dg')).toHaveCount(0);

	// The sidebar has only the parameters' values: no name, grid or background to change.
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByText('It has no parameters to set.')).toBeVisible();
	await expect(sidebar.getByRole('tab', { name: 'Widget' })).toHaveCount(0);
	await expect(sidebar.getByRole('textbox', { name: 'Name' })).toHaveCount(0);
	await expect(sidebar.getByText('Columns')).toHaveCount(0);
	await expect(sidebar.getByText('Keep Author’s State')).toHaveCount(0);
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	await expect(sidebar.getByRole('button', { name: 'Add Effect' })).toHaveCount(0);
});

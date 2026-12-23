/* The defaults JIG ships, as a new install opens on them (playwright.shipped.config.ts): Home, the
   workspaces open at first start and the ones that ship closed, and the Files workspace. */

import { expect, test } from '../fixtures.ts';
import type { Page } from '@playwright/test';

const tabs = (page: Page) => page.locator('.tb-tab');

/** The window opened, given longer the first time, while the dev server readies its modules. */
async function open(page: Page): Promise<void> {
	await page.goto('/');
	await expect(tabs(page).first()).toHaveText('Home', { timeout: 60_000 });
}

test('Home shows Welcome, a chat and the Inbox, and nothing of the testers’ tooling', async ({ page, request }) => {
	await open(page);
	// Welcome points at the docs and the walk-throughs, and fits its widget.
	const welcome = page.getByText('Welcome to JIG', { exact: true });
	await expect(welcome).toBeVisible();
	await expect(page.getByText('Help › Docs', { exact: true }).first()).toBeVisible();
	await expect(page.getByText(/Getting started/).first()).toBeVisible();
	await expect(page.getByText('Make Home yours', { exact: true })).toBeVisible();
	// A chat with the Assistant, and the Inbox's first things to try.
	await expect(page.getByText('Ready for instructions.')).toBeVisible();
	await expect(page.getByText(/Assistant has no model yet/)).toBeVisible();
	await expect(page.getByText('Choose a default chat model', { exact: true })).toBeVisible();
	await expect(page.getByText(/Feedback/)).toHaveCount(0);
	const body = await (await request.get('/api/dashboards/home')).json();
	expect(body.placements.map((p: { id: string }) => p.id)).toEqual(['welcome', 'chat', 'tasks']);
	await page.screenshot({ path: test.info().outputPath('home.png') });
});

test('the startup workspaces are open, and the closed ones are offered by + as workspace assets', async ({ page }) => {
	await open(page);
	await expect(tabs(page)).toHaveText(['Home', 'Chat', 'Tasks', 'Automation', 'Resources', 'Workflows', 'Agents', 'Layouts', 'Sites', 'Database', 'Files', 'Terminal']);
	await page.getByRole('button', { name: 'Add workspace', exact: true }).click();
	const add = page.locator('.mega');
	await add.locator('.mega-tab', { hasText: 'Workspace' }).click();
	await expect(add.locator('.mega-heading')).toHaveText(['Workspaces']);
	for (const name of ['Calendar', 'Contacts', 'Mail', 'Images', 'Media', '3D', 'Files'])
		await expect(add.getByRole('menuitem', { name, exact: true })).toBeVisible();
	await add.getByRole('menuitem', { name: 'Calendar', exact: true }).click();
	await expect(tabs(page).last()).toHaveText('Calendar');
	await expect(page.getByRole('toolbar', { name: 'Calendar header' })).toBeVisible();
	// The Canvas ships as a saved canvas.
	await page.getByRole('button', { name: 'Add workspace', exact: true }).click();
	await add.locator('.mega-tab', { hasText: 'Canvas' }).click();
	await expect(add.getByRole('menuitem', { name: 'Canvas', exact: true })).toBeVisible();
});

test('the Files workspace opens the files folder, made at first start, its header whole at 1400 px', async ({ page }) => {
	await open(page);
	await page.getByRole('tab', { name: 'Files' }).click();
	const header = page.getByRole('toolbar', { name: 'File Browser header' });
	await expect(header).toBeVisible();
	// The files folder's breadcrumb starts at Home, as Places names it.
	await expect(page.getByRole('navigation', { name: 'Folder' }).first()).toHaveText('Home');
	await expect(page.getByText(/No folder at/)).toHaveCount(0);
	const fits = await header.evaluate((el) => el.scrollWidth <= el.clientWidth + 1);
	expect(fits).toBe(true);
});

test('Chat with It opens the chat in the Chat workspace', async ({ page }) => {
	await open(page);
	await page.getByRole('tab', { name: 'Agents' }).click();
	// The Agents workspace has no Chat editor, so the chat opens in the Chat workspace's.
	const header = page.getByRole('toolbar', { name: 'Agents header' });
	await expect(header.getByRole('textbox', { name: 'Agent name' })).toHaveValue('Assistant');
	await header.getByRole('button', { name: 'Agent', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Chat with It' }).click();
	await expect(page.getByRole('tablist', { name: 'Workspaces' }).getByRole('tab', { name: 'Chat', exact: true })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('textbox', { name: 'Message' })).toHaveAttribute('placeholder', 'Message Assistant…');
});

test('New Widget from Home opens it in the Layouts workspace, not a pop-up', async ({ page }) => {
	await open(page);
	const main = page.locator('.db-main').first();
	await main.hover({ position: { x: 200, y: 200 } });
	await page.keyboard.press('e');
	await main.hover({ position: { x: 200, y: 200 } });
	await page.keyboard.press('Shift+A');
	const menu = page.getByRole('menu', { name: 'Add' });
	await menu.getByRole('tab', { name: 'Widgets' }).click();
	await menu.getByRole('menuitem', { name: /^New Widget/ }).click();
	await expect(tabs(page).filter({ hasText: 'Layouts' })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('toolbar', { name: 'Layout Editor header' })).toBeVisible();
	await expect(page.locator('.ep')).toHaveCount(0);
});

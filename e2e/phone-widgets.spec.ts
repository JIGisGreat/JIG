/* Area widgets on a phone's Home (docs/editors/window/phone.md): an editor placed on the
   dashboard keeps its toolbar and sidebar docked in its widget, as on a desktop, rather than
   sliding them over the screen, and nothing done with it on the phone is saved with the
   dashboard. They run in the browser suite's phone project (playwright.config.ts). */

import { expect, test } from './fixtures.ts';
import { PHONE } from './phone-size.ts';
import type { APIRequestContext } from '@playwright/test';

type Placement = Record<string, unknown> & { id: string; area?: unknown };

const home = async (request: APIRequestContext) => (await (await request.get('/api/dashboards/home')).json()) as { placements: Placement[] };

/** The Tasks widget as Home's dashboard keeps it. */
const saved = async (request: APIRequestContext) => JSON.stringify((await home(request)).placements.find((p) => p.id === 'tasks')?.area ?? null);

test('a Tasks widget on Home keeps its regions docked, and the phone saves nothing of it', async ({ page, request }) => {
	// Home's Tasks board with its list of lists and its sidebar open.
	const tasks = { lists: true, sidebar: true };
	const placements = (await home(request)).placements.map(({ target: _t, ...p }) => (p.id === 'tasks' ? { ...p, area: { type: 'tasks', spaces: { tasks }, settings: {} } } : p));
	const patched = await request.patch('/api/dashboards/home', { data: { placements } });
	expect(patched.ok(), await patched.text()).toBe(true);
	const before = await saved(request);

	await page.setViewportSize(PHONE);
	await page.goto('/');
	const header = page.getByRole('toolbar', { name: 'Tasks header' });
	await header.scrollIntoViewIfNeeded();
	await expect(header).toBeVisible({ timeout: 20000 });
	// Docked in the widget, as on a desktop (hidden there while the widget is too narrow for it):
	// nothing slid over the screen, and the dashboard's header still in reach.
	const widget = page.getByRole('group', { name: 'Tasks' });
	const lists = widget.locator('.etb[aria-label="Lists"]');
	await expect(lists).toHaveCount(1);
	await expect(widget.locator('.esb')).toHaveCount(1);
	await expect(page.locator('.etb.is-phone, .esb.is-phone')).toHaveCount(0);
	await expect(page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Sidebar' })).toBeVisible();

	// Used on the phone: Lists closed and opened, the dashboard's own sidebar slid in and closed.
	await header.getByRole('button', { name: 'Lists' }).click();
	await expect(lists).toHaveCount(0);
	await header.getByRole('button', { name: 'Lists' }).click();
	await expect(lists).toHaveCount(1);
	await expect(page.locator('.etb.is-phone')).toHaveCount(0);
	await header.getByRole('button', { name: 'Lists' }).click();
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.locator('.esb.is-phone');
	await expect(sidebar).toHaveCount(1);
	await sidebar.getByRole('button', { name: /^Close sidebar/ }).click();
	await expect(sidebar).toHaveCount(0);
	// Longer than a widget's editor takes to be saved (AreaWidget.svelte).
	await page.waitForTimeout(2500);
	expect(await saved(request)).toBe(before);

	// On a desktop the widget is as the dashboard keeps it, its Lists open.
	await page.setViewportSize({ width: 1400, height: 850 });
	await page.reload();
	await page.getByRole('tab', { name: 'Home' }).click();
	await expect(page.getByRole('complementary', { name: 'Lists' })).toBeVisible({ timeout: 20000 });
	expect(await saved(request)).toBe(before);
});

/* Show (docs/architecture/operations/window.md#show): what a request or a run from this window
   shows, opened as the command palette opens it; and Notify (#notify), what it tells, in the tray
   or as a toast alone. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

/** The tab's client id, from its events socket, and a request made as that tab. */
async function asTab(page: Page): Promise<(path: string, body: unknown) => Promise<number>> {
	const socket = page.waitForEvent('websocket', (ws) => ws.url().includes('/api/events'));
	await openLayout(page);
	const client = new URL((await socket).url()).searchParams.get('client') ?? '';
	expect(client).not.toBe('');
	return (path, body) =>
		page.evaluate(
			async ({ path, body, client }) =>
				(await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json', 'x-jig-client': client }, body: JSON.stringify(body) })).status,
			{ path, body, client }
		);
}

test('A request from the window shows what a key names there', async ({ page }) => {
	const post = await asTab(page);
	expect(await post('/api/show', { what: 'agent:assistant' })).toBe(200);
	const area = page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: 'Agents header' }) });
	await expect(area).toBeVisible();
	await expect(area.getByText('Assistant').first()).toBeVisible();
	// The area it swapped offers Back, as Open Editors' Swap Area does.
	await expect(page.getByRole('toolbar', { name: 'Agents header' }).getByRole('button', { name: 'Back' })).toBeVisible();

	// A workspace by its name, as its tab is clicked.
	expect(await post('/api/show', { what: 'workspace:home' })).toBe(200);
	await expect(page.getByRole('tab', { name: 'Home' })).toHaveAttribute('aria-selected', 'true');
});

test('A run started from the window shows an editor in it with the Show node', async ({ page }) => {
	const post = await asTab(page);
	const workflow = {
		id: 'show-calendar',
		name: 'Show the Calendar',
		root: 'root',
		groups: {
			root: {
				name: 'Show the Calendar',
				interface: { inputs: [], outputs: [{ id: 'r', name: 'Shown', type: 'bool' }] },
				nodes: [
					{ id: 's', type: 'system.show', values: { editor: 'calendar' } },
					{ id: 'out', type: 'core.group_output' }
				],
				links: [{ id: 'l', from: ['s', 'shown'], to: ['out', 'r'] }]
			}
		}
	};
	expect(await post('/api/run', { workflow })).toBe(200);
	await expect(page.getByRole('toolbar', { name: 'Calendar header' })).toBeVisible();
});

test('A notification is kept in the tray and shows what it names', async ({ page }) => {
	const post = await asTab(page);
	expect(await post('/api/notifications', { title: 'Backup done', text: '12 files', icon: 'lucide:archive', show: 'agent:assistant' })).toBe(200);
	await expect(page.locator('.toaster-top-right').getByText('Backup done: 12 files')).toBeVisible();
	await page.getByRole('button', { name: 'Notifications', exact: true }).click();
	const row = page.locator('.tp.win-chrome').getByRole('button', { name: /Backup done/ });
	await expect(row).toBeVisible();
	await row.click();
	await expect(page.getByRole('toolbar', { name: 'Agents header' })).toBeVisible();
	// Seen, it's gone from the tray.
	await page.getByRole('button', { name: 'Notifications', exact: true }).click();
	await expect(page.locator('.tp.win-chrome').getByRole('button', { name: /Backup done/ })).toHaveCount(0);
});

test('A toast alone shows in the window and isn’t kept', async ({ page }) => {
	const post = await asTab(page);
	expect(await post('/api/notifications', { title: 'Saved the draft', toast_only: true })).toBe(200);
	await expect(page.locator('.toaster-top-right').getByText('Saved the draft')).toBeVisible();
	await page.getByRole('button', { name: 'Notifications', exact: true }).click();
	await expect(page.locator('.tp.win-chrome')).toBeVisible();
	await expect(page.locator('.tp.win-chrome').getByText('Saved the draft')).toHaveCount(0);
});

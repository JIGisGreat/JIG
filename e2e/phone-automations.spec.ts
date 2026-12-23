/* Automations on a phone (docs/editors/automations.md#on-a-phone): a list in the table's place,
   drawn only where it's in view, each switched on and off and opening into its page, with Run
   Now and its runs; New Automation a form that makes what the desktop's New does; and a chat
   opened from anywhere going to the Chat tab (docs/editors/window/phone.md). They run in the
   browser suite's phone project (playwright.config.ts). */

import { expect, test } from './fixtures.ts';
import type { Locator, Page } from '@playwright/test';

const tabBar = (page: Page) => page.getByRole('tablist', { name: 'Places' });
const tab = (page: Page, name: string) => tabBar(page).getByRole('tab', { name, exact: true });
const CLEAR = 'lib:default-clear-temporary-chats:root';

async function fits(header: Locator) {
	await expect.poll(() => header.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
}

test('the automations are a list, switched there, each opening into its page with Run Now and its runs', async ({ page, request }) => {
	// Many, so the list draws only those in view.
	await Promise.all(Array.from({ length: 200 }, (_, i) => request.post('/api/automations', { data: { name: `Water bed ${String(i).padStart(3, '0')}`, triggers: [] } })));
	await page.goto('/');
	await tab(page, 'Automations').click();
	const header = page.getByRole('toolbar', { name: 'Automations header' });
	await fits(header);
	await expect(page.getByRole('table')).toHaveCount(0);
	const list = page.getByRole('list', { name: 'Automations' });
	const row = list.getByRole('listitem').filter({ hasText: 'Clear Temporary Chats' });
	await expect(row).toBeVisible();
	expect(await list.getByRole('listitem').count()).toBeLessThan(150);

	// Its switch, without opening it.
	await row.getByRole('checkbox', { name: 'Disable Clear Temporary Chats' }).click({ force: true });
	await expect.poll(async () => (await (await request.get('/api/automations/clear-temporary-chats')).json()).enabled).toBe(false);
	await expect(header.getByRole('button', { name: 'Back' })).toHaveCount(0);

	// Opened: what it runs and when, Run Now, and its runs.
	await row.getByRole('button').first().click();
	await expect(page.getByRole('heading', { name: 'Clear Temporary Chats' })).toBeVisible();
	await expect(page.getByText("Disabled: its triggers don't fire.")).toBeVisible();
	await fits(header);
	await page.getByRole('button', { name: 'Run Now' }).click();
	await expect.poll(async () => (await (await request.get('/api/automations/clear-temporary-chats')).json()).history.length, { timeout: 15000 }).toBeGreaterThan(0);
	await expect(page.getByText('Runs of “Clear Temporary Chats”')).toBeVisible();

	// Its settings slide in from the page.
	await page.getByRole('button', { name: 'Settings' }).click();
	const settings = page.getByRole('complementary', { name: 'Automation' });
	await expect(settings.getByRole('textbox', { name: 'Name' })).toHaveValue('Clear Temporary Chats');
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('button', { name: 'Close' }).click();

	await header.getByRole('button', { name: 'Back' }).click();
	await expect(list).toBeVisible();
	await expect(header.getByRole('button', { name: 'Back' })).toHaveCount(0);
});

test('New Automation is a form of menus, making what the desktop makes', async ({ page, request }) => {
	await page.goto('/');
	await tab(page, 'Automations').click();
	const header = page.getByRole('toolbar', { name: 'Automations header' });
	await header.getByRole('button', { name: 'New' }).click();
	const form = page.getByRole('form', { name: 'New Automation' });
	await expect(form).toBeVisible();
	await expect(form.getByRole('button', { name: 'Create' })).toBeDisabled();
	// Only JIG's own workflows: how to have one of the user's.
	await expect(form.getByText('An automation runs a workflow asset: mark one as an asset on a desktop.')).toBeVisible();

	await form.getByRole('textbox', { name: 'Name' }).fill('Morning digest');
	// A form not made yet: its tag fields keep Ctrl+Z, which isn't the window's undo.
	await expect(form.getByRole('textbox', { name: 'At' })).not.toHaveAttribute('data-window-undo');
	await form.getByRole('combobox', { name: 'Runs' }).click();
	// JIG's own workflows are folded under JIG.
	await page.getByRole('listbox', { name: 'Runs' }).getByRole('button', { name: 'JIG', exact: true }).click();
	await page.getByRole('option', { name: /^Clear Temporary Chats/ }).click();
	await form.getByRole('combobox', { name: 'Trigger' }).click();
	await page.getByRole('option', { name: 'At Start-up' }).click();
	await expect(form.getByText('Runs each time JIG starts.')).toBeVisible();
	await form.getByRole('button', { name: 'Create' }).click();

	// Its page, with Back to the list, and the automation as the engine made it.
	await expect(page.getByRole('heading', { name: 'Morning digest' })).toBeVisible();
	const made = async () => ((await (await request.get('/api/automations')).json()).automations as { name: string; run: { workflow?: string }; triggers: { kind: string }[] }[]).find((a) => a.name === 'Morning digest');
	await expect.poll(async () => (await made())?.run.workflow).toBe(CLEAR);
	expect((await made())!.triggers.map((x) => x.kind)).toEqual(['startup']);
	await header.getByRole('button', { name: 'Back' }).click();
	await expect(page.getByRole('list', { name: 'Automations' }).getByRole('listitem').filter({ hasText: 'Morning digest' })).toBeVisible();
});

test('a chat opened from another tab goes to the Chat tab, with Back to the chats', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Harbour notes' } })).json()) as { id: string };
	await page.goto('/');
	// Tasks, as Home's dashboard has a chat of its own, which a chat opened would show in.
	await tab(page, 'Tasks').click();
	await expect(page.getByRole('toolbar', { name: 'Tasks header' })).toBeVisible();
	// As a reply's Go to Chat, or the tray, does.
	await page.evaluate(async (id) => (await import('/src/lib/app/outcomes.svelte.ts')).goTo({ chat: id }), chat.id);
	await expect(tab(page, 'Chat')).toHaveAttribute('aria-selected', 'true');
	const header = page.getByRole('toolbar', { name: 'Chat header' });
	await expect(header).toBeVisible();
	await header.getByRole('button', { name: 'Back' }).click();
	await expect(page.getByRole('toolbar', { name: 'Chats header' })).toBeVisible();
	// Tasks kept its list.
	await tab(page, 'Tasks').click();
	await expect(page.getByRole('toolbar', { name: 'Tasks header' })).toBeVisible();
});

/* Chat and Tasks on a phone (docs/editors/chat/chats-list.md#on-a-phone,
   docs/editors/tasks.md#on-a-phone): the lists open into a chat and a task with Back, the composer
   stays above the keyboard with buttons big enough to tap, a task's fields are picked in the
   sidebar, the headers never scroll sideways, Undo is in the header's menu, a tab not shown keeps
   its temporary chat, and a question in the chat shown isn't toasted. They run in the browser
   suite's phone project (playwright.config.ts). */

import { expect, test } from './fixtures.ts';
import { PHONE } from './phone-size.ts';
import type { Locator, Page } from '@playwright/test';

const tabBar = (page: Page) => page.getByRole('tablist', { name: 'Places' });
const tab = (page: Page, name: string) => tabBar(page).getByRole('tab', { name, exact: true });

/** The header holds what it shows without scrolling sideways. */
async function fits(header: Locator) {
	await expect.poll(() => header.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
}

/** At least a fingertip's 44px high. */
async function tappable(button: Locator) {
	expect((await button.boundingBox())!.height).toBeGreaterThanOrEqual(43.5);
}

test('Chat starts on the Chats list, a chat opening in its place with Back, its composer usable', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Harbour notes' } })).json()) as { id: string };
	// Sending answered here, as the suite has no model.
	await page.route((url) => url.pathname === `/api/chats/${chat.id}/send`, (route) => {
		const at = new Date().toISOString();
		return route.fulfill({ json: { run: 'r1', reply_node: 'agent', chat: { ...chat, title: 'Harbour notes' }, message: { id: 'm1', seq: 1, at, role: 'user', content: 'When is high tide?' } } });
	});
	await page.routeWebSocket('**/api/runs/r1', () => undefined);

	await page.goto('/');
	await tab(page, 'Chat').click();
	const chats = page.getByRole('toolbar', { name: 'Chats header' });
	await expect(chats).toBeVisible();
	await page.getByRole('option', { name: /Harbour notes/ }).click();

	const header = page.getByRole('toolbar', { name: 'Chat header' });
	await expect(header.getByRole('textbox', { name: /name/i })).toHaveValue('Harbour notes');
	await fits(header);
	const composer = page.getByRole('group', { name: 'Message composer' });
	for (const name of ['Attach', 'Dictate', 'Send']) await tappable(composer.getByRole('button', { name, exact: true }));
	// iOS zooms into a field under 16px.
	const message = composer.getByRole('textbox', { name: 'Message' });
	expect(await message.evaluate((el) => parseFloat(getComputedStyle(el).fontSize))).toBeGreaterThanOrEqual(16);

	// The keyboard up (the page shortened, as Android's is): the composer above it, no tab bar.
	await message.click();
	await page.setViewportSize({ width: PHONE.width, height: 420 });
	await expect(tabBar(page)).toBeHidden();
	expect((await composer.boundingBox())!.y + (await composer.boundingBox())!.height).toBeLessThanOrEqual(420);
	await message.fill('When is high tide?');
	await composer.getByRole('button', { name: 'Send' }).click();
	await expect(page.locator('.ce-thread').getByText('When is high tide?')).toBeVisible();
	await page.setViewportSize(PHONE);
	await expect(tabBar(page)).toBeVisible();

	// Back to the list, and the tab pressed again goes back to it too.
	await header.getByRole('button', { name: 'Back' }).click();
	await expect(chats).toBeVisible();
	await page.getByRole('option', { name: /Harbour notes/ }).click();
	await expect(header).toBeVisible();
	await tab(page, 'Chat').click();
	await expect(chats).toBeVisible();
});

test('a temporary chat stays while its tab holds it, and goes when it’s left', async ({ page, request }) => {
	await page.goto('/');
	await tab(page, 'Chat').click();
	await page.getByRole('button', { name: 'Temporary Chat' }).click();
	const header = page.getByRole('toolbar', { name: 'Chat header' });
	await expect(header.getByText('Temporary')).toBeVisible();
	// It's made, temporary, by its first message.
	const made = page.waitForResponse((r) => r.url().endsWith('/api/chats') && r.request().method() === 'POST');
	await page.getByRole('textbox', { name: 'Message' }).fill('Hello');
	await page.keyboard.press('Enter');
	const id = ((await (await made).json()) as { id: string; temporary: boolean }).id;
	await expect(header.getByText('Temporary')).toBeVisible();

	await tab(page, 'Home').click();
	await tab(page, 'Chat').click();
	await expect(header.getByText('Temporary')).toBeVisible();
	expect((await request.get(`/api/chats/${id}`)).ok()).toBe(true);

	await header.getByRole('button', { name: 'Back' }).click();
	await expect.poll(async () => (await request.get(`/api/chats/${id}`)).status()).toBe(404);
});

test('Tasks on a phone: New in reach, a task tapped opens with Back, its fields picked and undone from the menu', async ({ page, request }) => {
	await request.post('/api/tasks', { data: { title: 'Plan the trip' } });
	const status = async () => {
		const lists = (await (await request.get('/api/tasks')).json()).lists as { tasks: { title: string; status_name: string }[] }[];
		return lists.flatMap((l) => l.tasks).find((x) => x.title === 'Plan the trip')?.status_name;
	};
	const before = await status();

	await page.goto('/');
	await tab(page, 'Tasks').click();
	const tasks = page.getByRole('toolbar', { name: 'Tasks header' });
	await fits(tasks);
	await expect(tasks.getByRole('button', { name: 'New' })).toBeInViewport();

	await page.getByRole('treeitem').filter({ hasText: 'Plan the trip' }).click();
	const header = page.getByRole('toolbar', { name: 'Task header' });
	await expect(page.getByRole('region', { name: 'Task', exact: true }).getByRole('heading')).toHaveText('Plan the trip');
	await fits(header);

	// The fields slide in over the page, the width of the screen beside the tabs' column, and the
	// pickers work there.
	await header.getByRole('button', { name: 'Sidebar' }).click();
	const picker = page.getByRole('combobox', { name: /^Status/ });
	const pane = page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tabpanel');
	expect(Math.round((await picker.boundingBox())!.width)).toBeGreaterThan((await pane.boundingBox())!.width * 0.85);
	expect(Math.round((await pane.boundingBox())!.width)).toBeGreaterThan(PHONE.width * 0.75);
	await picker.click();
	await page.getByRole('option', { name: 'Done' }).click();
	await expect.poll(status).toBe('Done');
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('button', { name: 'Close' }).click();

	// No top bar on a phone: Undo is in the header's menu, named by its step.
	await header.getByRole('button', { name: 'Menus' }).click();
	await page.getByRole('menuitem', { name: 'Undo Change Status' }).click();
	await expect.poll(status).toBe(before);
	await header.getByRole('button', { name: 'Menus' }).click();
	await expect(page.getByRole('menuitem', { name: 'Redo Change Status' })).toBeEnabled();
	await page.keyboard.press('Escape');

	await header.getByRole('button', { name: 'Back' }).click();
	await expect(tasks).toBeVisible();
});

test('a question in the chat on the Chat tab isn’t toasted, and one in a chat off screen is', async ({ page, request }) => {
	const made = async (title: string) => ((await (await request.post('/api/chats', { data: { agent: 'assistant', title } })).json()) as { id: string }).id;
	const here = await made('Harbour notes');
	const away = await made('Garden plans');
	// Questions from the chats' agent, which need no model, as chat.spec.ts's B18 makes them: the
	// engine's list says so once the test asks, and the events socket says the list changed.
	const asking: string[] = [];
	await page.route('**/api/approvals', (route) => {
		const at = new Date().toISOString();
		const asked = (chat: string, i: number) => ({
			id: `q${i}`, run: null, node: 'agent', call: `c${i}`, chat, arguments: { title: 'Buy milk' },
			tool: { key: 'node:tasks.create', label: 'Create Task', kind: 'node', side_effects: ['Creates a task'] },
			agent: { key: 'agent:assistant', name: 'Assistant' }, source: { kind: 'chat', id: chat },
			asked: at, expires: at, can_always: true
		});
		return route.fulfill({ json: { approvals: asking.map(asked) } });
	});
	let events: import('@playwright/test').WebSocketRoute | undefined;
	await page.routeWebSocket(/\/api\/events(\?|$)/, (ws) => {
		ws.connectToServer();
		events = ws;
	});
	const ask = (chat: string) => {
		asking.push(chat);
		events!.send(JSON.stringify({ type: 'changed', what: 'approvals', id: `q${asking.length - 1}`, action: 'asked' }));
	};
	const toasted = page.getByRole('status').filter({ hasText: 'Assistant wants to use Create Task' });

	await page.goto('/');
	await tab(page, 'Chat').click();
	await page.getByRole('option', { name: /Harbour notes/ }).click();
	await expect(page.getByRole('toolbar', { name: 'Chat header' }).getByRole('textbox', { name: /name/i })).toHaveValue('Harbour notes');

	// Asked in the chat shown: the chat asks it, and there's no toast.
	ask(here);
	await expect(page.getByRole('button', { name: 'Allow Once' })).toBeVisible();
	await expect(toasted).toHaveCount(0);

	// Asked in a chat the phone doesn't show: a toast.
	ask(away);
	await expect(toasted).toBeVisible();
});

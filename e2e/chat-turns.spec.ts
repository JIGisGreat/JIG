/* Starting and following a chat's turns in the Chat editor (docs/editors/chat/chat-editor.md): a
 * new chat saved by its first message, Esc in the composer, Edit's caret, JIG's own naming call
 * left out of the sidebar, Browse searching the engine, a waiting question's Review once its chat
 * is left, and the status bar naming a turn by its chat (QA). */

import type { Page } from '@playwright/test';
import { expect, openLayout, openSavedAs, test } from './fixtures.ts';

async function openChatEditor(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
}

async function browseTo(page: Page, name: string | RegExp) {
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: typeof name === 'string' ? new RegExp(`^${name}`) : name }).click();
}

const chatCount = async (page: Page) => ((await (await page.request.get('/api/chats')).json()) as { total: number }).total;

test('New Chat saves nothing until its first message, sent at once, and the status bar names the turn by its chat (QA-80, QA-74, QA-83)', async ({ page }) => {
	await openChatEditor(page);
	const before = await chatCount(page);
	for (let i = 0; i < 3; i++) {
		await page.getByRole('button', { name: 'Browse chats' }).click();
		await page.getByRole('menuitem', { name: 'New Chat', exact: true }).click();
	}
	const message = page.getByRole('textbox', { name: 'Message' });
	await expect(message).toBeFocused();
	expect(await chatCount(page)).toBe(before);
	// Typed and sent straight away: the chat is made by the message, which goes to it.
	await message.fill('Plan the garden');
	await message.press('Enter');
	await expect(message).toHaveValue('');
	await expect.poll(() => chatCount(page)).toBe(before + 1);
	const chats = ((await (await page.request.get('/api/chats')).json()) as { chats: { id: string; title: string }[] }).chats;
	const made = chats.find((c) => c.title === 'Plan the garden')!;
	const got = (await (await page.request.get(`/api/chats/${made.id}`)).json()) as { messages_list: { content: string }[] };
	expect(got.messages_list[0].content).toBe('Plan the garden');
	// The suite's engine has no model, so the turn fails: said of the chat, not its behaviour.
	const status = page.getByRole('group', { name: 'Status bar' });
	await expect(status.getByText(/^The reply in “Plan the garden” failed/).first()).toBeVisible();
});

test('Esc in the composer stops the reply, Edit puts the caret in its box, and the naming call stays out of the sidebar (QA-71, QA-72, QA-82)', async ({ page }) => {
	const chat = (await (await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Long' } })).json()) as { id: string };
	const at = new Date().toISOString();
	const asked = { id: 'm1', seq: 1, at, role: 'user', content: 'Write a lot' };
	let sending = false;
	await page.route((url) => url.pathname === `/api/chats/${chat.id}/send`, (route) => {
		sending = true;
		return route.fulfill({ json: { run: 'r2', reply_node: 'agent', quiet: ['name'], chat: { ...chat, title: 'Long' }, message: asked } });
	});
	// The engine's chat as though the message had been sent: the editor reads it again once the
	// turn ends, and takes messages once the engine has let the chat go.
	await page.route((url) => url.pathname === `/api/chats/${chat.id}`, async (route) => {
		if (route.request().method() !== 'GET') return route.continue();
		const res = await route.fetch();
		const body = await res.json();
		await route.fulfill({ response: res, json: { ...body, messages_list: sending ? [asked] : [] } });
	});
	let socket: { send: (m: string) => void } | null = null;
	await page.routeWebSocket('**/api/runs/r2', (ws) => {
		socket = ws;
	});
	await page.setViewportSize({ width: 1000, height: 800 });
	await openChatEditor(page);
	await browseTo(page, 'Long');
	const message = page.getByRole('textbox', { name: 'Message' });
	await message.fill('Write a lot');
	await message.press('Enter');
	await expect.poll(() => socket !== null).toBe(true);
	socket!.send(JSON.stringify({ type: 'run_started' }));
	const say = (node: string, text: string) => socket!.send(JSON.stringify({ type: 'node_stream', node, channel: 'text', text }));
	socket!.send(JSON.stringify({ type: 'node_started', node: 'plan', label: 'Planner' }));
	socket!.send(JSON.stringify({ type: 'node_started', node: 'name/title', label: 'Title' }));
	say('plan', 'A plan on the way.');
	say('name/title', 'A Named Chat');
	say('agent', 'Writing it now.');

	// The caret is still in the composer after sending: Esc there stops the reply.
	await expect(message).toBeFocused();
	const stop = page.waitForRequest((r) => r.url().endsWith(`/api/chats/${chat.id}/stop`) && r.method() === 'POST');
	await message.press('Escape');
	await stop;

	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Chat details' });
	await expect(sidebar.getByText('A plan on the way.')).toBeVisible();
	await expect(sidebar.getByText('A Named Chat')).toHaveCount(0);
	socket!.send(JSON.stringify({ type: 'done', status: 'cancelled' }));

	// Edit on the message puts the caret in its box, so typing edits it rather than the area's keys.
	const sent = page.locator('.ce-msg--user').filter({ hasText: 'Write a lot' });
	await sent.hover();
	await sent.getByRole('button', { name: 'Edit', exact: true }).click();
	const box = page.getByRole('textbox', { name: 'Edit message' });
	await expect(box).toBeFocused();
	await page.keyboard.type(' now');
	await expect(box).toHaveValue('Write a lot now');
	await expect(page.getByRole('listbox', { name: 'Chats' })).toBeVisible(); // T didn't hide it
});

test('Browse finds a chat older than those it lists, through the engine, by its title or its messages (QA-73)', async ({ page }) => {
	await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Old harbour notes' } });
	const tides = (await (await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Tide tables' } })).json()) as { id: string };
	await page.request.post(`/api/chats/${tides.id}/messages`, { data: { role: 'user', content: 'Ask the lighthouse keeper' } });
	await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Garden plans' } });
	// As though it were past the newest thousand: the list without a search leaves it out.
	await page.route((url) => url.pathname === '/api/chats' && !url.searchParams.get('search'), async (route) => {
		const res = await route.fetch();
		const body = (await res.json()) as { chats: { title: string }[] };
		body.chats = body.chats.filter((c) => c.title !== 'Old harbour notes');
		await route.fulfill({ response: res, json: body });
	});
	await openChatEditor(page);
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await expect(page.getByRole('menuitem', { name: /^Garden plans/ })).toBeVisible();
	await page.keyboard.type('harb');
	await page.getByRole('menuitem', { name: /^Old harbour notes/ }).click();
	const name = page.getByRole('toolbar', { name: 'Chat header' }).getByRole('textbox', { name: 'Chat name' });
	await expect(name).toHaveValue('Old harbour notes');
	// Words only a message holds: what the engine found is shown, not searched again by title.
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.keyboard.type('lighthouse');
	await page.getByRole('menuitem', { name: /^Tide tables/ }).click();
	await expect(name).toHaveValue('Tide tables');
});

test('a question waiting in a chat is offered for Review once the chat is left (QA-79)', async ({ page }) => {
	const asking = (await (await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Asking' } })).json()) as { id: string };
	await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Other' } });
	await page.route('**/api/approvals', (route) => {
		const at = new Date().toISOString();
		const asked = {
			id: 'q1', run: null, node: 'agent', call: 'c1', chat: asking.id, arguments: { file: 'notes.txt' }, reaches: [],
			tool: { key: 'node:file.save_text', label: 'Save Text', kind: 'node', side_effects: [] },
			agent: { key: 'agent:assistant', name: 'Assistant' }, source: { kind: 'chat', id: asking.id },
			asked: at, expires: at, can_always: true
		};
		return route.fulfill({ json: { approvals: [asked] } });
	});
	await openChatEditor(page);
	await browseTo(page, 'Asking');
	await expect(page.getByRole('group', { name: 'Approve a tool call' })).toBeVisible();
	const review = page.getByRole('button', { name: 'Review', exact: true });
	await expect(review).toHaveCount(0);
	await browseTo(page, 'Other');
	await expect(page.getByText('Assistant wants to use Save Text')).toBeVisible();
	await review.click();
	await expect(page.getByRole('dialog', { name: 'System Notifications' })).toBeVisible();
});

test('a model field lists its models when clicked, not only from its arrow (QA-83)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'AI', exact: true }).click();
	await page.getByRole('tablist', { name: 'AI tabs' }).getByRole('tab', { name: 'Default Models', exact: true }).click();
	await page.getByRole('combobox', { name: 'Chat', exact: true }).click();
	await expect(page.getByRole('listbox', { name: 'Chat' }).getByText('Ollama', { exact: true })).toBeVisible();
});

test('the composer waits from a reply’s end until it’s saved and shown, as the engine holds the chat till then', async ({ page }) => {
	const chat = (await (await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Saving' } })).json()) as { id: string; title: string };
	const at = new Date().toISOString();
	const asked = { id: 'm1', seq: 1, at, role: 'user', content: 'Write it' };
	let sends = 0;
	await page.route((url) => url.pathname === `/api/chats/${chat.id}/send`, (route) => {
		sends++;
		return route.fulfill({ json: { run: 'r3', reply_node: 'agent', quiet: [], chat, message: asked } });
	});
	// The engine is still saving the reply until `saved`: the chat is held, and the reply isn't in.
	let saved = false;
	await page.route((url) => url.pathname === `/api/chats/${chat.id}`, async (route) => {
		if (route.request().method() !== 'GET') return route.continue();
		const res = await route.fetch();
		const body = await res.json();
		const reply = { id: 'm2', seq: 2, at, role: 'assistant', content: 'Written.', run: 'r3', status: 'done' };
		const listed = !sends ? [] : saved ? [asked, reply] : [asked];
		await route.fulfill({ response: res, json: { ...body, running: !!sends && !saved, turn: null, messages_list: listed } });
	});
	let socket: { send: (m: string) => void } | null = null;
	await page.routeWebSocket('**/api/runs/r3', (ws) => {
		socket = ws;
	});
	await openChatEditor(page);
	await browseTo(page, 'Saving');
	const message = page.getByRole('textbox', { name: 'Message' });
	await message.fill('Write it');
	await message.press('Enter');
	await expect.poll(() => socket !== null).toBe(true);
	socket!.send(JSON.stringify({ type: 'run_started' }));
	socket!.send(JSON.stringify({ type: 'node_stream', node: 'agent', channel: 'text', text: 'Written.' }));
	socket!.send(JSON.stringify({ type: 'done', status: 'succeeded' }));
	const sendButton = page.getByRole('button', { name: 'Send', exact: true });
	// Past the read a moment after the run ends, the reply still isn't saved: no Send yet.
	await page.waitForTimeout(2000);
	await expect(sendButton).toHaveCount(0);
	await message.fill('Too soon');
	await message.press('Enter');
	expect(sends).toBe(1);
	await expect(message).toHaveValue('Too soon');
	// Saved and announced (any change to the chat reads it again): the composer takes messages.
	saved = true;
	await page.request.patch(`/api/chats/${chat.id}`, { data: { pinned: true } });
	await expect(sendButton).toBeVisible();
	await expect(page.getByText('Written.', { exact: true })).toHaveCount(1);
});

test('a new chat made after its area has moved on: a temporary one is let go unsent, an ordinary one sent, and the composer keeps the text', async ({ page }) => {
	await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Other' } });
	let release = () => {};
	let held = new Promise<void>((done) => (release = done));
	await page.route((url) => url.pathname === '/api/chats', async (route) => {
		if (route.request().method() === 'POST') await held;
		await route.continue();
	});
	const temporaries = async () => ((await (await page.request.get('/api/chats?temporary=true')).json()) as { total: number }).total;
	const titled = async (title: string) => ((await (await page.request.get('/api/chats')).json()) as { chats: { id: string; title: string }[] }).chats.find((c) => c.title === title);
	await openChatEditor(page);
	const message = page.getByRole('textbox', { name: 'Message' });

	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: 'New Temporary Chat', exact: true }).click();
	await message.fill('Never sent');
	const made = page.waitForResponse((r) => r.url().endsWith('/api/chats') && r.request().method() === 'POST');
	const deleted = page.waitForRequest((r) => r.method() === 'DELETE' && /\/api\/chats\/[^/]+$/.test(new URL(r.url()).pathname));
	await message.press('Enter');
	await browseTo(page, 'Other');
	release();
	await made;
	await deleted;
	await expect.poll(temporaries).toBe(0);
	await expect(message).toHaveValue('Never sent');

	held = new Promise<void>((done) => (release = done));
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: 'New Chat', exact: true }).click();
	await message.fill('Kept here');
	await message.press('Enter');
	await browseTo(page, 'Other');
	release();
	await expect.poll(async () => !!(await titled('Kept here'))).toBe(true);
	const got = (await (await page.request.get(`/api/chats/${(await titled('Kept here'))!.id}`)).json()) as { messages_list: { content: string }[] };
	expect(got.messages_list[0].content).toBe('Kept here');
	const name = page.getByRole('toolbar', { name: 'Chat header' }).getByRole('textbox', { name: 'Chat name' });
	await expect(name).toHaveValue('Other');
	await expect(message).toHaveValue('Kept here');
});

test('a new chat started from a Chats list is selected there once its first message makes it', async ({ page, request }) => {
	await request.post('/api/chats', { data: { agent: 'assistant', title: 'Plan One' } });
	await openSavedAs(page, request, 'chats');
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	const list = page.getByRole('listbox', { name: 'Chats' }).first();
	await list.getByRole('option').filter({ hasText: 'Plan One' }).click();
	await expect(list.getByRole('option', { selected: true })).toHaveText(/Plan One/);
	await page.getByRole('toolbar', { name: 'Chats header' }).getByRole('button', { name: 'Chat', exact: true }).click();
	await page.getByRole('menuitem', { name: 'New Chat', exact: true }).click();
	const message = page.getByRole('textbox', { name: 'Message' });
	await message.fill('Plan Two');
	await message.press('Enter');
	await expect(list.getByRole('option', { selected: true })).toHaveText(/Plan Two/);
});

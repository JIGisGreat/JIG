/* The Chat editor (docs/editors/chat/README.md): its sidebar fits a turn’s steps (23d2), a new
 * chat’s greeting sits a third of the way down (146a), a message’s versions (F3c), summaries (F3f),
  * and only the reply written in the chat (d54a). */

import type { Page } from '@playwright/test';
import { expect, openLayout, openSavedAs, test, undoable } from './fixtures.ts';

/** Opens the chat a test made from Browse, its row named from `name` on. The menu follows the
    list as it's read, should it open before (B87, H81). */
async function browseTo(page: Page, name: string) {
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: new RegExp(`^${name}`) }).click();
}

test('a browser opened before its list is read lists it as it lands, keeping what was typed (H81)', async ({ page, request }) => {
	for (const title of ['Harbour notes', 'Garden plans']) await request.post('/api/chats', { data: { agent: 'assistant', title } });
	// The Chat editor's list is held until the browser is open and searched.
	let release = () => {};
	const held = new Promise<void>((done) => (release = done));
	await page.route((url) => url.pathname === '/api/chats', async (route) => {
		await held;
		await route.continue();
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.keyboard.type('harb');
	await expect(page.getByText('No matches')).toBeVisible();
	release();
	await expect(page.getByRole('menuitem', { name: /^Harbour notes/ })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: /^Garden plans/ })).toHaveCount(0);
	await expect(page.getByRole('textbox', { name: 'Search…' })).toHaveValue('harb');
});

const LONG = 'The user created a test memory entry to verify the system’s functionality, and then some more words';

test('fits a turn’s steps in the sidebar (23d2)', async ({ page }) => {
	const chat = (await (await page.request.post('/api/chats', { data: { agent: 'assistant' } })).json()) as { id: string };
	// A reply with a tool call, as a model would leave one.
	await page.route((url) => url.pathname === `/api/chats/${chat.id}`, async (route) => {
		const res = await route.fetch();
		const body = (await res.json()) as { messages_list: unknown[] };
		const at = new Date().toISOString();
		body.messages_list = [
			{ id: 'm1', seq: 1, at, role: 'user', content: 'Remember this.' },
			{
				id: 'm2', seq: 2, at, role: 'assistant', content: 'Saved.',
				activity: {
					duration_ms: 5000,
					steps: [{
						node: 'n', call: 'c', tool: 'remember', label: 'Remember', kind: 'node', ok: true, duration_ms: 5000,
						arguments: { text: LONG }, result: { Saved: [{ at, text: LONG }] }
					}]
				}
			}
		];
		await route.fulfill({ response: res, json: body });
	});
	// A small window, but with room for the sidebar beside the Chats list and the chat; any
	// narrower and the sidebar is hidden as too small.
	await page.setViewportSize({ width: 1000, height: 800 });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await browseTo(page, 'New chat');
	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Chat details' });
	await expect(sidebar.getByText('Remember', { exact: true })).toBeVisible();
	// Nothing in it reaches past its edges: the Timeline's dots did, on the left.
	const over = await page.getByRole('tabpanel').evaluate((el) => {
		const { left, right } = el.getBoundingClientRect();
		return [...el.querySelectorAll('*')]
			.filter((e) => { const r = e.getBoundingClientRect(); return r.right > right + 0.5 || r.left < left - 0.5; })
			.map((e) => e.className);
	});
	expect(over).toEqual([]);
});

test("the Chats list is the Chat editor's toolbar, showing chats there (ca5c)", async ({ page, request }) => {
	for (const title of ['First', 'Second']) await request.post('/api/chats', { data: { agent: 'assistant', title } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Chat header' });
	const list = page.getByRole('listbox', { name: 'Chats' });
	// Open in a new Chat editor; a chat clicked there shows in this area.
	await list.getByText('Second', { exact: true }).click();
	const name = header.getByRole('textbox', { name: 'Chat name' });
	await expect(name).toHaveValue('Second');
	await list.getByText('First', { exact: true }).click();
	await expect(name).toHaveValue('First');
	// T over the area closes it, as the status bar says (found after E4c).
	await page.locator('.ce-main').hover();
	const status = page.getByRole('group', { name: 'Status bar' });
	await expect(status.getByText('T / N', { exact: true })).toBeVisible();
	await page.keyboard.press('t');
	await expect(list).toHaveCount(0);
	await header.getByRole('button', { name: 'List' }).click();
	await expect(list).toBeVisible();
});

test('the chat already selected in the Chats editor opens again when clicked (d697)', async ({ page, request }) => {
	for (const title of ['Plan One', 'Plan Two']) await request.post('/api/chats', { data: { agent: 'assistant', title } });
	await openSavedAs(page, request, 'chats');
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Chat header' });
	const name = header.getByRole('textbox', { name: 'Chat name' });
	const list = page.getByRole('listbox', { name: 'Chats' }).first();
	await list.getByRole('option').filter({ hasText: 'Plan One' }).click();
	await expect(name).toHaveValue('Plan One');
	// The Chat editor moves on to another; Plan One, still selected in the list, shows again.
	await browseTo(page, 'Plan Two');
	await expect(name).toHaveValue('Plan Two');
	await list.getByRole('option').filter({ hasText: 'Plan One' }).click();
	await expect(name).toHaveValue('Plan One');
});

test('several chats are selected in the Chats editor, pinned in one undo step and deleted after one question (8aaa)', async ({ page, request }) => {
	for (const title of ['Plan One', 'Plan Two', 'Plan Three']) await request.post('/api/chats', { data: { agent: 'assistant', title } });
	const chats = async () => ((await (await request.get('/api/chats')).json()).chats as { title: string; pinned: boolean }[]).filter((c) => c.title.startsWith('Plan'));
	// An area saved as Chats, which is no longer offered (E96).
	await openSavedAs(page, request, 'chats');
	const list = page.getByRole('listbox', { name: 'Chats' });
	const row = (title: string) => list.getByRole('option').filter({ hasText: title });

	await row('Plan One').click();
	await row('Plan Two').click({ modifiers: ['Control'] });
	await expect(list.getByRole('option', { selected: true })).toHaveCount(2);
	// A click on the list's empty space leaves the one shown.
	const box = (await list.boundingBox())!;
	await page.mouse.click(box.x + box.width / 2, box.y + box.height - 10);
	await expect(list.getByRole('option', { selected: true })).toHaveCount(1);
	await row('Plan One').click({ modifiers: ['Control'] });
	await expect(list.getByRole('option', { selected: true })).toHaveCount(2);

	await row('Plan Two').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Pin', exact: true }).click();
	await expect.poll(async () => (await chats()).filter((c) => c.pinned).length).toBe(2);
	await undoable(page, 'Pin Chats');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await chats()).filter((c) => c.pinned).length).toBe(0);

	await list.hover();
	await page.keyboard.press('x');
	await page.getByRole('dialog', { name: 'Delete 2 chats?' }).getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(async () => (await chats()).map((c) => c.title)).toEqual(['Plan Three']);
});

test('shows a question asked while its chat was in another workspace (B18)', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Asking' } })).json()) as { id: string };
	// A question from the chat's agent, which needs no model: the engine's list says so once the
	// test asks, and the events socket says the list changed.
	let asking = false;
	await page.route('**/api/approvals', (route) => {
		const at = new Date().toISOString();
		const asked = {
			id: 'q1', run: null, node: 'agent', call: 'c1', chat: chat.id, arguments: { title: 'Buy milk' },
			tool: { key: 'node:tasks.create', label: 'Create Task', kind: 'node', side_effects: ['Creates a task'] },
			agent: { key: 'agent:assistant', name: 'Assistant' }, source: { kind: 'chat', id: chat.id },
			asked: at, expires: at, can_always: true
		};
		return route.fulfill({ json: { approvals: asking ? [asked] : [] } });
	});
	let events: import('@playwright/test').WebSocketRoute | undefined;
	await page.routeWebSocket(/\/api\/events(\?|$)/, (ws) => {
		ws.connectToServer();
		events = ws;
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('listbox', { name: 'Chats' }).getByText('Asking', { exact: true }).click();
	await expect(page.getByRole('toolbar', { name: 'Chat header' }).getByRole('textbox', { name: 'Chat name' })).toHaveValue('Asking');

	// Asked while Home is in front, so the chat's editor is gone: it made the chat, and the chat's
	// questions stopped following the list with it.
	await page.getByRole('tab', { name: 'Home' }).click();
	asking = true;
	events!.send(JSON.stringify({ type: 'changed', what: 'approvals', id: 'q1', action: 'asked' }));
	await expect(page.getByText('Assistant wants to use Create Task')).toBeVisible();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(page.getByRole('button', { name: 'Allow Once' })).toBeVisible();
});

test('Allow for This Chat answers the question for the chat (1f98)', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Asking' } })).json()) as { id: string };
	// A question as B18's test makes one; the engine's tests cover what the answer does after.
	let asking = true;
	let answer: unknown;
	await page.route('**/api/approvals', (route) => {
		const at = new Date().toISOString();
		const asked = {
			id: 'q1', run: null, node: 'agent', call: 'c1', chat: chat.id, arguments: { title: 'Buy milk' },
			tool: { key: 'node:tasks.create', label: 'Create Task', kind: 'node', side_effects: ['Creates a task'] },
			agent: { key: 'agent:assistant', name: 'Assistant' }, source: { kind: 'chat', id: chat.id },
			asked: at, expires: at, can_always: true
		};
		return route.fulfill({ json: { approvals: asking ? [asked] : [] } });
	});
	let events: import('@playwright/test').WebSocketRoute | undefined;
	await page.routeWebSocket(/\/api\/events(\?|$)/, (ws) => {
		ws.connectToServer();
		events = ws;
	});
	await page.route('**/api/approvals/q1', (route) => {
		answer = route.request().postDataJSON();
		asking = false;
		events!.send(JSON.stringify({ type: 'changed', what: 'approvals', id: 'q1', action: 'answered' }));
		return route.fulfill({ json: { id: 'q1', answer: 'chat' } });
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('listbox', { name: 'Chats' }).getByText('Asking', { exact: true }).click();
	const allow = page.getByRole('button', { name: 'Allow for This Chat' });
	await allow.click();
	await expect.poll(() => answer).toEqual({ answer: 'chat' });
	await expect(allow).toHaveCount(0);
});

test('each message is in a box, see-through with its own Opacity and Blur, and outlined, from View (E22)', async ({ page }) => {
	const chat = (await (await page.request.post('/api/chats', { data: { agent: 'assistant' } })).json()) as { id: string };
	await page.route((url) => url.pathname === `/api/chats/${chat.id}`, async (route) => {
		const res = await route.fetch();
		const body = (await res.json()) as { messages_list: unknown[] };
		const at = new Date().toISOString();
		body.messages_list = [
			{ id: 'm1', seq: 1, at, role: 'user', content: 'Hello.' },
			{ id: 'm2', seq: 2, at, role: 'assistant', content: 'Hi there.' }
		];
		await route.fulfill({ response: res, json: body });
	});
	await page.setViewportSize({ width: 1000, height: 800 });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await browseTo(page, 'New chat');
	const reply = page.locator('.ce-box').filter({ hasText: 'Hi there.' });
	const style = (prop: 'backgroundColor' | 'backdropFilter') => reply.evaluate((el, p) => getComputedStyle(el)[p], prop);
	await expect(reply).toBeVisible();
	expect(await style('backdropFilter')).toBe('none');

	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	// Opacity and Blur show only while the boxes are see-through.
	await expect(sidebar.getByRole('slider', { name: 'Message Opacity (%)' })).toHaveCount(0);
	await sidebar.getByRole('combobox', { name: /^Message Boxes/ }).click();
	await page.getByRole('option', { name: 'See-through', exact: true }).click();
	await expect.poll(() => style('backdropFilter')).toBe('blur(8px)');
	await sidebar.getByRole('slider', { name: 'Message Blur (px)' }).focus();
	await page.keyboard.press('Enter');
	await sidebar.getByRole('textbox', { name: 'Message Blur (px)' }).fill('20');
	await page.keyboard.press('Enter');
	await expect.poll(() => style('backdropFilter')).toBe('blur(20px)');
	// Back to Preferences' blur.
	await sidebar.getByRole('button', { name: 'Back to Preferences (8)' }).click();
	await expect.poll(() => style('backdropFilter')).toBe('blur(8px)');
	// No outline until Message Outlines is on.
	const outline = () => reply.evaluate((el) => getComputedStyle(el).borderTopColor);
	expect(await outline()).toBe('rgba(0, 0, 0, 0)');
	await sidebar.getByRole('combobox', { name: /^Message Outlines/ }).click();
	await page.getByRole('option', { name: 'On', exact: true }).click();
	await expect.poll(outline).not.toBe('rgba(0, 0, 0, 0)');
});

test('a new chat’s greeting sits a third of the way down the conversation (146a)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	// With no chats yet, the editor shows the one the next message starts.
	const greeting = page.locator('.ce-greeting');
	await expect(greeting).toBeVisible();
	const g = (await greeting.boundingBox())!;
	const view = (await page.locator('.ce-scroll').boundingBox())!;
	// The space above it is half the space below.
	const ratio = (g.y - view.y) / (view.y + view.height - g.y - g.height);
	expect(ratio).toBeGreaterThan(0.4);
	expect(ratio).toBeLessThan(0.6);
});

test('a message’s versions show as ‹ 2 / 2 ›, the arrows another, an undo step (F3c)', async ({ page, request }) => {
	// Two versions of a message: the turns fail with no model, but each edit is kept.
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant' } })).json()) as { id: string };
	const path = `/api/chats/${chat.id}`;
	await request.post(`${path}/send`, { data: { text: 'First words' } });
	await expect.poll(async () => (await (await request.get(path)).json()).messages).toBe(2);
	const first = (await (await request.get(path)).json()).messages_list[0];
	await request.post(`${path}/send`, { data: { text: 'Edited words', edit: first.id } });
	await expect.poll(async () => (await (await request.get(path)).json()).messages_list[0].versions?.length).toBe(2);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await browseTo(page, 'First words');
	const thread = page.locator('.ce-thread');
	await expect(thread.getByText('2 / 2')).toBeVisible();
	await thread.getByRole('button', { name: 'Previous version' }).click();
	await expect(thread.getByText('First words')).toBeVisible();
	await expect(thread.getByText('1 / 2')).toBeVisible();

	// The edit box says how long the old version is kept.
	await thread.locator('.ce-msg--user').hover();
	await thread.getByRole('button', { name: 'Edit' }).click();
	await expect(thread.getByText('The old version is kept for 30 days.')).toBeVisible();
	await thread.getByRole('button', { name: 'Cancel' }).click();

	await page.locator('.ce-scroll').hover();
	await page.keyboard.press('Control+z');
	await expect(thread.getByText('Edited words')).toBeVisible();
	await expect(thread.getByText('2 / 2')).toBeVisible();
});

test('a summary is a line between messages that unfolds to it (F3f)', async ({ page }) => {
	const chat = (await (await page.request.post('/api/chats', { data: { agent: 'assistant' } })).json()) as { id: string };
	await page.route((url) => url.pathname === `/api/chats/${chat.id}`, async (route) => {
		const res = await route.fetch();
		const body = (await res.json()) as { messages_list: unknown[] };
		const at = new Date().toISOString();
		body.messages_list = [
			{ id: 'm1', seq: 1, at, role: 'user', content: 'Hello.' },
			{ id: 'm2', seq: 2, at, role: 'assistant', content: 'Hi there.' },
			{ id: 's1', seq: 2, at, role: 'user', content: 'The user greeted the agent.', summary: { covers: ['m1', 'm2'] } },
			{ id: 'm3', seq: 3, at, role: 'user', content: 'And then?' }
		];
		await route.fulfill({ response: res, json: body });
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await browseTo(page, 'New chat');
	const thread = page.locator('.ce-thread');
	const line = thread.getByRole('button', { name: 'Earlier messages summarized' });
	await expect(line).toBeVisible();
	await expect(thread.getByText('The user greeted the agent.')).toHaveCount(0);
	// It isn't a message of the user's: no box, no Edit.
	await expect(thread.locator('.ce-msg--user')).toHaveCount(2);
	await line.click();
	await expect(line).toHaveAttribute('aria-expanded', 'true');
	await expect(thread.getByText('The user greeted the agent.')).toBeVisible();
});

test('only the reply’s node writes in the chat, the others’ text in the sidebar (d54a)', async ({ page }) => {
	const chat = (await (await page.request.post('/api/chats', { data: { agent: 'assistant' } })).json()) as { id: string };
	// A turn whose Planner (a Chat node) writes before the agent answers, as the engine streams it.
	await page.route((url) => url.pathname === `/api/chats/${chat.id}/send`, (route) => {
		const at = new Date().toISOString();
		return route.fulfill({
			json: {
				run: 'r1', reply_node: 'agent', chat: { ...chat, title: 'Plan it' },
				message: { id: 'm1', seq: 1, at, role: 'user', content: 'Plan it' }
			}
		});
	});
	let socket: { send: (m: string) => void } | null = null;
	await page.routeWebSocket('**/api/runs/r1', (ws) => {
		socket = ws;
	});
	const stream = (node: string, text: string) => socket!.send(JSON.stringify({ type: 'node_stream', node, channel: 'text', text }));

	await page.setViewportSize({ width: 1000, height: 800 });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await browseTo(page, 'New chat');
	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	await page.getByRole('textbox', { name: 'Message' }).fill('Plan it');
	await page.getByRole('button', { name: 'Send' }).click();
	await expect.poll(() => socket !== null).toBe(true);
	socket!.send(JSON.stringify({ type: 'run_started' }));
	socket!.send(JSON.stringify({ type: 'node_started', node: 'plan', label: 'Planner' }));
	stream('plan', 'Step one, step two');
	const sidebar = page.getByRole('complementary', { name: 'Chat details' });
	const thread = page.locator('.ce-thread');
	await expect(sidebar.getByText('Written on the Way')).toBeVisible();
	await expect(sidebar.getByText('Step one, step two')).toBeVisible();
	await expect(thread.getByText('Step one, step two')).toHaveCount(0);
	stream('agent', 'Here is the plan.');
	await expect(thread.getByText('Here is the plan.')).toBeVisible();
	await expect(thread.getByText('Step one, step two')).toHaveCount(0);
});

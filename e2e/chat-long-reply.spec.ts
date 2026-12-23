/* A long reply as it streams (docs/editors/chat/chat-editor.md#sidebar-n): the conversation follows
   its end, and the sidebar's thinking and what the turn wrote on the way follow theirs (E98). */

import { expect, openLayout, test } from './fixtures.ts';

/** Opens the chat a test made from Browse. */
async function browseTo(page: import('@playwright/test').Page, name: string) {
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: new RegExp(`^${name}`) }).click();
}

test('a long reply and the sidebar’s thinking keep showing their end as they stream (E98)', async ({ page }) => {
	const chat = (await (await page.request.post('/api/chats', { data: { agent: 'assistant' } })).json()) as { id: string };
	await page.route((url) => url.pathname === `/api/chats/${chat.id}/send`, (route) => {
		const at = new Date().toISOString();
		return route.fulfill({
			json: {
				run: 'r2', reply_node: 'agent', chat: { ...chat, title: 'Long' },
				message: { id: 'm1', seq: 1, at, role: 'user', content: 'Write a lot' }
			}
		});
	});
	let socket: { send: (m: string) => void } | null = null;
	await page.routeWebSocket('**/api/runs/r2', (ws) => {
		socket = ws;
	});
	await page.setViewportSize({ width: 1000, height: 800 });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await browseTo(page, 'New chat');
	await page.getByRole('textbox', { name: 'Message' }).fill('Write a lot');
	await page.getByRole('button', { name: 'Send' }).click();
	await expect.poll(() => socket !== null).toBe(true);
	socket!.send(JSON.stringify({ type: 'run_started' }));
	// Well past the sidebar's height, in many small chunks as a model writes.
	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const thread = page.locator('.ce-thread');
	const say = (node: string, channel: string, text: string) => socket!.send(JSON.stringify({ type: 'node_stream', node, channel, text }));
	socket!.send(JSON.stringify({ type: 'node_started', node: 'plan', label: 'Planner' }));
	for (let n = 1; n <= 150; n++) {
		say('plan', 'thinking', `Thought number ${n}, reasoned on the way.\n\n`);
		say('plan', 'text', `Plan line ${n}, written on the way.\n\n`);
		say('agent', 'text', `Paragraph number ${n} of a long reply, written while the agent works.\n\n`);
	}
	await expect(thread.getByText('Paragraph number 150 of a long reply')).toBeInViewport();
	// Both of the sidebar's boxes are taller than their limit and show their end.
	const boxes = page.locator('.ts-thinking');
	await expect(boxes).toHaveCount(2);
	for (const box of await boxes.all()) {
		const [high, below] = await box.evaluate((e) => [e.scrollHeight > e.clientHeight, e.scrollHeight - e.scrollTop - e.clientHeight]);
		expect(high).toBe(true);
		expect(below).toBeLessThan(2);
	}
	say('agent', 'text', 'The very last words.');
	await expect(thread.getByText('The very last words.')).toBeInViewport();
});

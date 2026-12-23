/* A chat's own task list (docs/automation/tasks.md#chats-lists, F3n): its tasks in the chat's
   sidebar, ticked off there, and the list under a folded Chats section in the Tasks editor. */

import { expect, openLayout, test } from './fixtures.ts';

test('a chat’s tasks show in its sidebar and under Chats in Tasks', async ({ page, request }) => {
	const chat = (await (await request.post('/api/chats', { data: { agent: 'assistant' } })).json()) as { id: string };
	await request.patch(`/api/chats/${chat.id}`, { data: { title: 'Plan the garden' } });
	await request.post('/api/task-lists', { data: { id: `chat-${chat.id}`, name: 'Plan the garden', chat: chat.id } });
	const beds = await (await request.post('/api/tasks', { data: { title: 'Measure the beds', list: `chat-${chat.id}` } })).json();
	await request.post('/api/tasks', { data: { title: 'North bed', parent: beds.id, list: `chat-${chat.id}` } });
	await request.post('/api/tasks', { data: { title: 'Order compost', list: `chat-${chat.id}` } });
	await request.post('/api/task-lists', { data: { name: 'Groceries' } });

	await page.setViewportSize({ width: 1000, height: 800 });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: /^Plan the garden/ }).click();
	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Chat details' });

	// Its tasks, the subtask under its parent, ticked off here.
	await expect(sidebar.getByText('0 of 3 done')).toBeVisible();
	await expect(sidebar.getByText('North bed')).toBeVisible();
	await sidebar.locator('label').filter({ has: page.getByRole('checkbox') }).nth(2).click();
	await expect(sidebar.getByText('1 of 3 done')).toBeVisible();
	const lists = (await (await request.get('/api/tasks')).json()).lists as { chat?: string; tasks: { title: string; status: string }[] }[];
	expect(lists.find((l) => l.chat === chat.id)!.tasks.find((t) => t.title === 'Order compost')!.status).toBe('done');

	// In Tasks, the chat's list is under Chats, folded until opened.
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	const chats = page.getByRole('button', { name: /^Chats/ });
	await expect(chats).toHaveAttribute('aria-expanded', 'false');
	await expect(page.getByRole('button', { name: 'Groceries' })).toBeVisible();
	await expect(page.getByRole('button', { name: /^Plan the garden/ })).toHaveCount(0);
	await chats.click();
	await page.getByRole('button', { name: /^Plan the garden/ }).click();
	await expect(page.getByRole('treeitem').filter({ hasText: 'Measure the beds' })).toBeVisible();
});

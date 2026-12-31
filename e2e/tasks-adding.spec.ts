/* Adding and ticking off tasks in the Tasks editor (docs/editors/tasks.md#the-tasks): a board's New
   opens its card's title in the sidebar to be typed over, and a task ticked off in the list stays
   a moment, fading, then is counted under "1 done · Show"; and changes made elsewhere are
   followed. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Listed = { title: string; status: string };
const titles = async (request: APIRequestContext) =>
	((await (await request.get('/api/tasks')).json()).lists as { tasks: Listed[] }[]).flatMap((l) => l.tasks.map((t) => t.title));

async function openTasks(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	return page.getByRole('toolbar', { name: 'Tasks header' });
}

test("a board's New opens the new task's title, selected, so typing names it (QA-94)", async ({ page, request }) => {
	const header = await openTasks(page);
	await header.getByText('Board', { exact: true }).click();
	await header.getByRole('button', { name: 'New', exact: true }).click();
	const title = page.getByRole('textbox', { name: 'Title' });
	await expect(title).toBeFocused();
	// Space and letters are the title's, never New again or a shortcut.
	await page.keyboard.type('Water the plants');
	await page.keyboard.press('Enter');
	await expect.poll(() => titles(request)).toEqual(['Water the plants']);
});

test('a task ticked off in the list fades, then is counted, and Show brings the done back (Q-25d)', async ({ page, request }) => {
	await request.post('/api/tasks', { data: { title: 'Buy milk' } });
	await request.post('/api/tasks', { data: { title: 'Call Bo' } });
	await openTasks(page);
	const row = page.locator('.tr-row').filter({ hasText: 'Buy milk' });
	await row.getByRole('checkbox', { name: 'Mark it done' }).click({ force: true });
	// Still there a moment, fading, in its place.
	await expect(row).toHaveClass(/is-fading/);
	await expect(row).toHaveCount(0, { timeout: 5000 });
	await expect(page.getByText('1 done')).toBeVisible();
	await page.getByRole('button', { name: 'Show', exact: true }).click();
	await expect(page.locator('.tr-row').filter({ hasText: 'Buy milk' })).toBeVisible();
	await expect(page.getByText('1 done')).toHaveCount(0);
});

test('ticked, opened again and ticked while fading, a task is counted once, and undo drops it (Q-25d)', async ({ page, request }) => {
	await request.post('/api/tasks', { data: { title: 'Buy milk' } });
	await request.post('/api/tasks', { data: { title: 'Call Bo' } });
	await openTasks(page);
	const row = page.locator('.tr-row').filter({ hasText: 'Buy milk' });
	await row.getByRole('checkbox', { name: 'Mark it done' }).click({ force: true });
	await row.getByRole('checkbox', { name: 'Open it again' }).click({ force: true });
	await expect(row).not.toHaveClass(/is-fading/);
	await row.getByRole('checkbox', { name: 'Mark it done' }).click({ force: true });
	await expect(row).toHaveCount(0, { timeout: 5000 });
	await expect(page.getByText('1 done')).toBeVisible();
	// Each tick's own timer only: never counted twice.
	await page.waitForTimeout(2000);
	await expect(page.getByText('1 done')).toBeVisible();
	await expect(page.getByText('2 done')).toHaveCount(0);
	// Opened again by undo: back in the list, and no longer counted.
	await page.keyboard.press('Control+z');
	await expect(page.locator('.tr-row').filter({ hasText: 'Buy milk' })).toBeVisible();
	await expect(page.getByText('1 done')).toHaveCount(0);
});

test('changes made elsewhere are followed: a rename in place, a move, a delete with its subtask (H190)', async ({ page, request }) => {
	const a = await (await request.post('/api/tasks', { data: { title: 'Buy milk' } })).json();
	await request.post('/api/tasks', { data: { title: 'Oat milk', parent: a.id } });
	const b = await (await request.post('/api/tasks', { data: { title: 'Call Bo' } })).json();
	await openTasks(page);
	const rows = page.locator('.tr-row');
	await expect(rows).toHaveCount(3);
	// Announced with the task, put in place; then moved and deleted, read again or taken out.
	await request.patch('/api/tasks', { data: [{ id: b.id, title: 'Call Bea' }] });
	await expect(rows.filter({ hasText: 'Call Bea' })).toBeVisible();
	await request.patch('/api/tasks', { data: [{ id: b.id, before: a.id }] });
	await expect(rows.first()).toContainText('Call Bea');
	await request.delete('/api/tasks', { data: [a.id] });
	await expect(rows).toHaveCount(1);
	await expect(rows.first()).toContainText('Call Bea');
});

test('tasks made or moved, here or elsewhere, are put in place without reading the lists again, and undo too', async ({ page, request }) => {
	const a = await (await request.post('/api/tasks', { data: { title: 'Buy milk' } })).json();
	const b = await (await request.post('/api/tasks', { data: { title: 'Call Bo' } })).json();
	const work = await (await request.post('/api/task-lists', { data: { name: 'Work' } })).json();
	await openTasks(page);
	const rows = page.locator('.tr-row');
	await expect(rows).toHaveCount(2);
	let reads = 0;
	page.on('request', (r) => void (r.method() === 'GET' && new URL(r.url()).pathname === '/api/tasks' && reads++));
	// Elsewhere: made with a subtask, moved first with it, and one moved to another list.
	const [c] = await (await request.post('/api/tasks', { data: [{ title: 'Cut grass' }] })).json();
	await request.post('/api/tasks', { data: [{ title: 'Front lawn', parent: c.id }] });
	await expect(rows).toHaveCount(4);
	await request.patch('/api/tasks', { data: [{ id: c.id, before: a.id }] });
	await expect(rows.first()).toContainText('Cut grass');
	await expect(rows.nth(1)).toContainText('Front lawn');
	await request.patch('/api/tasks', { data: [{ id: b.id, list: work.id }] });
	await expect(rows).toHaveCount(3);
	await expect(rows.last()).toContainText('Buy milk');
	// Here: moved to another list by its menu, and the move undone.
	await rows.filter({ hasText: 'Buy milk' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Move to List' }).hover();
	await page.getByRole('menuitem', { name: 'Work', exact: true }).click();
	await expect(rows).toHaveCount(2);
	await page.keyboard.press('Control+z');
	await expect(rows).toHaveCount(3);
	await expect(rows.last()).toContainText('Buy milk');
	await page.locator('.tl-name', { hasText: 'Work' }).click();
	await expect(rows).toHaveCount(1);
	await expect(rows.first()).toContainText('Call Bo');
	expect(reads).toBe(0);
});

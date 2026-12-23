/* Acting on several selected in the Tasks and Automations editors
   (docs/editors/window/area-header.md#selecting-many, 8aaa): each change to them all one undo step.
   The Database's is in database.spec.ts. */

import { expect, openLayout, test, undoable } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

async function editor(page: Page, name: string) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name, exact: true }).click();
}

const allTasks = async (request: APIRequestContext) =>
	(await (await request.get('/api/tasks')).json()).lists.flatMap((l: { id: string; tasks: { title: string; status: string; parent: string | null }[] }) =>
		l.tasks.map((t) => ({ ...t, list: l.id }))
	) as { title: string; status: string; parent: string | null; list: string }[];

test('tasks selected together are given a status, made subtasks, moved and deleted, each one undo step (8aaa)', async ({ page, request }) => {
	for (const title of ['Bulk one', 'Bulk two', 'Bulk three']) await request.post('/api/tasks', { data: { title } });
	const other = await (await request.post('/api/task-lists', { data: { name: 'Elsewhere' } })).json();
	const find = async (title: string) => (await allTasks(request)).find((t) => t.title === title)!;
	await editor(page, 'Tasks');

	const row = (title: string) => page.getByRole('treeitem').filter({ hasText: title });
	await row('Bulk one').click();
	await row('Bulk three').click({ modifiers: ['Shift'] });
	await expect(page.locator('[role="treeitem"][aria-selected="true"]')).toHaveCount(3);

	// Status, from a selected one's right-click.
	await row('Bulk two').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Status' }).hover();
	await page.getByRole('menuitem', { name: 'Doing', exact: true }).click();
	await expect.poll(async () => (await find('Bulk three')).status).toBe('doing');
	expect((await find('Bulk one')).status).toBe('doing');
	await undoable(page, 'Change Status');

	// Tab: the last two under the first.
	await row('Bulk two').click();
	await row('Bulk three').click({ modifiers: ['Control'] });
	await page.keyboard.press('Tab');
	await expect.poll(async () => (await find('Bulk three')).parent).toBeTruthy();
	const one = await (await request.get('/api/tasks')).json();
	const parent = one.lists.flatMap((l: { tasks: { id: string; title: string }[] }) => l.tasks).find((t: { title: string }) => t.title === 'Bulk one').id;
	expect((await find('Bulk two')).parent).toBe(parent);
	await undoable(page, 'Make Subtasks');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => [(await find('Bulk two')).parent, (await find('Bulk three')).parent]).toEqual([null, null]);

	// Move to List, from the Task menu, all three.
	await row('Bulk one').click();
	await row('Bulk three').click({ modifiers: ['Shift'] });
	await page.getByRole('toolbar', { name: 'Tasks header' }).getByRole('button', { name: 'Task', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Move to List' }).hover();
	await page.getByRole('menuitem', { name: 'Elsewhere', exact: true }).click();
	await expect.poll(async () => (await find('Bulk three')).list).toBe(other.id);
	expect((await find('Bulk one')).list).toBe(other.id);
	await undoable(page, 'Move Tasks');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await allTasks(request)).filter((t) => t.list === other.id).length).toBe(0);
	// Back in their places, in order.
	expect((await allTasks(request)).filter((t) => t.title.startsWith('Bulk')).map((t) => t.title)).toEqual(['Bulk one', 'Bulk two', 'Bulk three']);

	// X deletes them all, and one undo brings them all back: a request each (E49).
	const changes: string[] = [];
	page.on('request', (r) => {
		if (r.method() !== 'GET' && new URL(r.url()).pathname.startsWith('/api/tasks')) changes.push(`${r.method()} ${new URL(r.url()).pathname}`);
	});
	await row('Bulk one').click();
	await row('Bulk three').click({ modifiers: ['Shift'] });
	await page.keyboard.press('x');
	await expect.poll(async () => (await allTasks(request)).filter((t) => t.title.startsWith('Bulk')).length).toBe(0);
	await undoable(page, 'Delete Tasks');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await allTasks(request)).filter((t) => t.title.startsWith('Bulk')).length).toBe(3);
	expect(changes).toEqual(['DELETE /api/tasks', 'POST /api/tasks']);
});

test('automations selected together are disabled and deleted, each one undo step (8aaa)', async ({ page, request }) => {
	for (const name of ['Bulk A', 'Bulk B', 'Bulk C']) await request.post('/api/automations', { data: { name, enabled: true, triggers: [{ kind: 'startup' }] } });
	const listed = async () => ((await (await request.get('/api/automations')).json()).automations as { name: string; enabled: boolean }[]).filter((a) => a.name.startsWith('Bulk'));
	await editor(page, 'Automations');

	const row = (name: string) => page.locator('tbody tr').filter({ hasText: name });
	await row('Bulk A').click();
	await row('Bulk C').click({ modifiers: ['Shift'] });
	await expect(page.locator('tbody tr[aria-selected="true"]')).toHaveCount(3);
	// A click on the empty space below leaves the one shown.
	const table = (await page.locator('tbody').boundingBox())!;
	await page.mouse.click(table.x + 40, table.y + table.height + 30);
	await expect(page.locator('tbody tr[aria-selected="true"]')).toHaveCount(1);
	await page.keyboard.press('a');
	await expect(page.locator('tbody tr[aria-selected="true"]')).toHaveCount(await page.locator('tbody tr').count());

	await row('Bulk B').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Disable', exact: true }).click();
	await expect.poll(async () => (await listed()).every((a) => !a.enabled)).toBe(true);
	await undoable(page, 'Disable Automations');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await listed()).every((a) => a.enabled)).toBe(true);

	await page.keyboard.press('x');
	await expect.poll(async () => (await listed()).length).toBe(0);
	await undoable(page, 'Delete Automations');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await listed()).length).toBe(3);
});

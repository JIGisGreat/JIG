/* Each list's statuses in the Tasks editor (docs/editors/tasks.md#statuses): a list's own set as
   its board's columns and Status menu, All Lists merging the lists' sets by name (F9b), and Edit
   Statuses… (F9c), the default set's names kept in English unless New Data is translated (B57). */

import { pseudo } from '../src/lib/i18n/translate.ts';
import { expect, openLayout, test } from './fixtures.ts';

const SHIP = [
	{ id: 'idea', name: 'Idea', category: 'planned' },
	{ id: 'ready', name: 'To Do', category: 'open' },
	{ id: 'building', name: 'Building', category: 'active', colour: 'warning' },
	{ id: 'shipped', name: 'Shipped', category: 'done' },
	{ id: 'dropped', name: 'Dropped', category: 'cancelled' }
];

test("a list's own statuses are its board's columns and Status menu, merged by name in All Lists (1348)", async ({ page, request }) => {
	const made = await (await request.post('/api/task-lists', { data: { name: 'Ship' } })).json();
	await request.patch(`/api/task-lists/${made.id}`, { data: { statuses: SHIP } });
	await request.post('/api/tasks', { data: { title: 'Engine', list: made.id } });
	await request.post('/api/tasks', { data: { title: 'Errand', status: 'doing' } });
	const status = async (title: string) =>
		((await (await request.get('/api/tasks')).json()).lists as { tasks: { title: string; status: string }[] }[])
			.flatMap((l) => l.tasks).find((t) => t.title === title)?.status;

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.locator('.tl-row').filter({ hasText: 'Ship' }).click();
	await page.getByRole('toolbar', { name: 'Tasks header' }).getByText('Board', { exact: true }).click();
	await expect(page.locator('.tb > [role="list"]')).toHaveCount(5);
	await expect(page.getByRole('list', { name: 'Building' })).toBeVisible();

	// Its Status menu offers its own, and the task takes one.
	await page.getByText('Engine', { exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Status' }).hover();
	await expect(page.getByRole('menuitem', { name: 'Doing', exact: true })).toHaveCount(0);
	await page.getByRole('menuitem', { name: 'Building', exact: true }).click();
	await expect.poll(() => status('Engine')).toBe('building');

	// All Lists: the eight, with Ship's own names among them, To Do once.
	await page.locator('.tl-row').filter({ hasText: 'All Lists' }).click();
	await expect(page.locator('.tb > [role="list"]')).toHaveCount(12);
	await expect(page.getByRole('list', { name: 'To Do' })).toHaveCount(1);
	await expect(page.getByRole('list', { name: 'Building' }).getByText('Engine')).toBeVisible();

	// Several of both lists given a merged status: each takes its own list's of that name.
	await page.getByText('Errand', { exact: true }).click();
	await page.getByText('Engine', { exact: true }).click({ modifiers: ['Control'] });
	await page.getByText('Engine', { exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Status' }).hover();
	await page.getByRole('menuitem', { name: 'To Do', exact: true }).click();
	await expect.poll(() => status('Engine')).toBe('ready');
	expect(await status('Errand')).toBe('todo');
});

test('Edit Statuses renames, adds and deletes, moving the deleted one\'s tasks, as one undo step (1348)', async ({ page, request }) => {
	const made = await (await request.post('/api/task-lists', { data: { name: 'Studio' } })).json();
	await request.post('/api/tasks', { data: { title: 'Mixing', list: made.id, status: 'for_review' } });
	const list = async () => ((await (await request.get('/api/tasks')).json()).lists as { id: string; own_statuses: boolean; statuses: { id: string; name: string }[]; tasks: { title: string; status: string }[] }[])
		.find((l) => l.id === made.id);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.locator('.tl-row').filter({ hasText: 'Studio' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Edit Statuses…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Statuses of “Studio”' });

	// Rename Doing, add one to Done, and delete For Review, its task going to Approved.
	const active = dialog.getByRole('list', { name: 'Active' });
	await active.getByRole('textbox').first().fill('Building');
	await dialog.getByRole('button', { name: 'Add a status to Done' }).click();
	await page.keyboard.type('Shipped');
	await active.getByRole('listitem').filter({ hasText: '1 task' }).getByRole('button', { name: 'Delete “For Review”' }).click();
	await active.getByRole('combobox', { name: 'Where its tasks go' }).click();
	await page.getByRole('option', { name: 'Approved' }).click();
	await active.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(dialog.getByRole('button', { name: 'Delete “On Hold”' })).toBeEnabled();
	await expect(dialog.getByRole('button', { name: 'Every category keeps a status' }).first()).toBeDisabled();
	await dialog.getByRole('button', { name: 'Done', exact: true }).click();

	await expect.poll(async () => (await list())?.statuses.map((s) => s.name)).toEqual(
		['Planned', 'To Do', 'Building', 'Approved', 'On Hold', 'Done', 'Shipped', 'Cancelled']);
	const after = await list();
	expect(after?.statuses[2].id).toBe('doing');
	expect(after?.tasks[0].status).toBe('approved');

	// One undo step puts the default set back, and the task's status.
	await page.locator('.tl-row').filter({ hasText: 'Studio' }).hover();
	// Each step's one request moves the task, then the editor reads the lists again before the next.
	const reread = () => page.waitForResponse((r) => r.url().endsWith('/api/tasks') && r.request().method() === 'GET');
	const undone = reread();
	await page.keyboard.press('Control+z');
	await undone;
	await expect.poll(async () => (await list())?.tasks[0].status).toBe('for_review');
	expect((await list())?.own_statuses).toBe(false);
	await page.keyboard.press('Control+Shift+z');
	await expect.poll(async () => (await list())?.tasks[0].status).toBe('approved');
	expect((await list())?.statuses.map((s) => s.name)).toContain('Shipped');

	// Copy From the default set, kept with Done.
	await page.locator('.tl-row').filter({ hasText: 'Studio' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Edit Statuses…' }).click();
	await dialog.getByRole('button', { name: 'Copy From' }).click();
	await page.getByRole('menuitem', { name: 'The Default Set' }).click();
	await expect(dialog.getByRole('list', { name: 'Active' }).getByRole('listitem')).toHaveCount(4);
	await dialog.getByRole('button', { name: 'Done', exact: true }).click();
	await expect.poll(async () => (await list())?.own_statuses).toBe(false);
});

test('a status moves a place by keys on its grip, its menu and its row\'s right-click (B92)', async ({ page, request }) => {
	const made = await (await request.post('/api/task-lists', { data: { name: 'Order' } })).json();
	const names = async () => ((await (await request.get('/api/tasks')).json()).lists as { id: string; statuses: { name: string }[] }[])
		.find((l) => l.id === made.id)?.statuses.map((s) => s.name);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.locator('.tl-row').filter({ hasText: 'Order' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Edit Statuses…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Statuses of “Order”' });
	const active = dialog.getByRole('list', { name: 'Active' });
	const order = () => active.getByRole('textbox').evaluateAll((els) => els.map((e) => (e as HTMLInputElement).value));
	await expect.poll(order).toEqual(['Doing', 'For Review', 'Approved', 'On Hold']);

	const grip = active.getByRole('button', { name: 'Move “Doing”' });
	await grip.focus();
	await page.keyboard.press('ArrowDown');
	await page.keyboard.press('ArrowDown');
	await expect.poll(order).toEqual(['For Review', 'Approved', 'Doing', 'On Hold']);
	await expect(grip).toBeFocused();
	await page.keyboard.press('ArrowUp');
	await expect.poll(order).toEqual(['For Review', 'Doing', 'Approved', 'On Hold']);

	// The row's right-click, the last one's Move Down off; the grip's own menu.
	await active.getByRole('listitem').last().click({ button: 'right', position: { x: 4, y: 4 } });
	await expect(page.getByRole('menuitem', { name: /Move Down/ })).toBeDisabled();
	await page.getByRole('menuitem', { name: /Move Up/ }).click();
	await expect.poll(order).toEqual(['For Review', 'Doing', 'On Hold', 'Approved']);
	await active.getByRole('button', { name: 'Move “For Review”' }).click();
	await expect(page.getByRole('menuitem', { name: /Move Up/ })).toBeDisabled();
	await page.getByRole('menuitem', { name: /Move Down/ }).click();
	await expect.poll(order).toEqual(['Doing', 'For Review', 'On Hold', 'Approved']);

	await dialog.getByRole('button', { name: 'Done', exact: true }).click();
	// Kept in the set's places: the default set's last Active one comes after Done.
	await expect.poll(names).toEqual(['Planned', 'To Do', 'Doing', 'For Review', 'On Hold', 'Done', 'Approved', 'Cancelled']);
});

test("Edit Statuses keeps the default set's names as made, not as the interface shows them (B57)", async ({ page, request }) => {
	const made = await (await request.post('/api/task-lists', { data: { name: 'Atelier' } })).json();
	const names = async () => ((await (await request.get('/api/tasks')).json()).lists as { id: string; own_statuses: boolean; statuses: { name: string }[] }[])
		.find((l) => l.id === made.id);

	// The pseudo-language for the interface, with New Data left in English.
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Interface', exact: true }).click();
	await page.getByRole('combobox', { name: 'Language' }).click();
	await page.getByRole('option', { name: 'Pseudo-language', exact: true }).click();
	await page.getByRole('tabpanel').getByText(pseudo('New Data'), { exact: true }).click();
	await page.getByRole('button', { name: pseudo('Editor type: {editor}').replace('{editor}', pseudo('Preferences')), exact: true }).click();
	await page.getByRole('menuitem', { name: pseudo('Tasks'), exact: true }).click();

	await page.locator('.tl-row').filter({ hasText: 'Atelier' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: pseudo('Edit Statuses…') }).click();
	const dialog = page.getByRole('dialog', { name: pseudo('Statuses of “{name}”').replace('{name}', 'Atelier') });
	await expect(dialog.getByRole('textbox').nth(1)).toHaveValue(pseudo('To Do'));
	await dialog.getByRole('button', { name: pseudo('Add a status to {category}').replace('{category}', pseudo('Done')) }).click();
	await dialog.getByRole('button', { name: pseudo('Done'), exact: true }).click();

	await expect.poll(async () => (await names())?.own_statuses).toBe(true);
	expect((await names())?.statuses.map((s) => s.name)).toEqual(
		['Planned', 'To Do', 'Doing', 'For Review', 'Approved', 'Done', 'New Status', 'On Hold', 'Cancelled']);
});

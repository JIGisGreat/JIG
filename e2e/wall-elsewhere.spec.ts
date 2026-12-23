/* A wall display is one dashboard, with nowhere else to go
   (docs/editors/dashboard/wall-display.md): Home with Tasks, Chats, a Chat and a node editor in
   area widgets. A task's and a chat's menus offer no Open in… or Edit Agent, a chat clicked in the
   list is shown in the wall's own Chat widget, the node editor's browser makes nothing, and a
   delete cancelled keeps the selection, which a delete on the desktop, which doesn't ask, still
   moves. */

import { expect, test } from './fixtures.ts';
import type { APIRequestContext, Locator, Page } from '@playwright/test';

/** Home with the four area widgets. */
async function setUp(request: APIRequestContext) {
	const area = (type: string, spaces: Record<string, unknown>) => ({ type, spaces, settings: {} });
	const placements = [
		{ id: 'tasks', source: 'area', x: 0, y: 0, w: 6, h: 5, area: area('tasks', { tasks: { lists: false, sidebar: false } }) },
		{ id: 'node', source: 'area', x: 6, y: 0, w: 6, h: 5, area: area('node', { node: { workflow: 'default-text-basics', toolbar: false, sidebar: false, tab: 'node' } }) },
		{ id: 'chats', source: 'area', x: 0, y: 5, w: 4, h: 6, area: area('chats', {}) },
		{ id: 'chat', source: 'area', x: 4, y: 5, w: 8, h: 6, area: area('chat', {}) }
	];
	const patched = await request.patch('/api/dashboards/home', { data: { placements } });
	expect(patched.ok(), await patched.text()).toBe(true);
	for (const title of ['Feed the cat', 'Water the plants']) await request.post('/api/tasks', { data: { title } });
}

const row = (tasks: Locator, title: string) => tasks.getByRole('treeitem').filter({ hasText: title });

/** Right-click a task and choose Delete. */
async function deleteTask(page: Page, tasks: Locator, title: string) {
	await row(tasks, title).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete' }).click();
}

test('a wall offers nothing that goes elsewhere, shows a chat in its own widget, and a cancelled delete keeps the selection', async ({ page, request }) => {
	await setUp(request);
	for (const title of ['Tide tables', 'Harbour notes']) await request.post('/api/chats', { data: { agent: 'assistant', title } });
	await page.goto('/full/home');
	const wall = page.locator('[data-area="wall"]');
	const tasks = wall.locator('[data-area="wall~home~tasks"]');
	await expect(row(tasks, 'Water the plants')).toBeVisible({ timeout: 15000 });

	// A task's right-click: no Open in Task Editor, no Open Workflow.
	await row(tasks, 'Water the plants').click();
	await row(tasks, 'Water the plants').click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Delete' })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: /^Open in / })).toHaveCount(0);
	await expect(page.getByRole('menuitem', { name: 'Open Workflow' })).toHaveCount(0);
	await page.keyboard.press('Escape');

	// Deleting, cancelled: the same task stays selected.
	await deleteTask(page, tasks, 'Water the plants');
	const asking = page.getByRole('dialog', { name: 'Delete “Water the plants”?' });
	await asking.getByRole('button', { name: 'Cancel' }).click();
	await expect(asking).toHaveCount(0);
	await expect(row(tasks, 'Water the plants')).toHaveAttribute('aria-selected', 'true');
	await expect(row(tasks, 'Feed the cat')).toHaveAttribute('aria-selected', 'false');

	// A chat's right-click: no Edit Agent; clicked, it's shown in the wall's own Chat widget.
	const chats = wall.locator('[data-area="wall~home~chats"]');
	const harbour = chats.getByRole('option', { name: /Harbour notes/ });
	await harbour.click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Delete' })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: /^(Edit Agent|Open in |Go to |Show in )/ })).toHaveCount(0);
	await page.keyboard.press('Escape');
	// The list may start with one selected, which a click doesn't show again: another first.
	await chats.getByRole('option', { name: /Tide tables/ }).click();
	await harbour.click();
	const chat = wall.locator('[data-area="wall~home~chat"]');
	await expect(chat.getByRole('toolbar', { name: 'Chat header' }).getByRole('textbox', { name: /name/i })).toHaveValue('Harbour notes');
	await expect(page).toHaveURL(/\/full\/home$/);

	// The node editor's browser makes nothing.
	const node = wall.locator('[data-area="wall~home~node"]');
	await node.getByRole('button', { name: 'Browse workflows' }).click();
	const menu = page.getByRole('menu', { name: 'Workflows' });
	await expect(menu).toBeVisible();
	await expect(menu.getByRole('menuitem', { name: 'New Workflow' })).toHaveCount(0);
	await expect(menu.getByRole('menuitem', { name: 'New Behaviour' })).toHaveCount(0);
	await page.keyboard.press('Escape');
});

test('on the desktop a task’s menu opens it elsewhere, and a delete, unasked, moves the selection', async ({ page, request }) => {
	await setUp(request);
	await page.goto('/');
	const tasks = page.locator('[data-area$="~home~tasks"]');
	await expect(row(tasks, 'Water the plants')).toBeVisible({ timeout: 15000 });
	await row(tasks, 'Water the plants').click();
	await row(tasks, 'Water the plants').click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Open in Task Editor' })).toBeVisible();
	await page.keyboard.press('Escape');
	await deleteTask(page, tasks, 'Water the plants');
	await expect(page.getByRole('dialog')).toHaveCount(0);
	await expect(row(tasks, 'Water the plants')).toHaveCount(0);
	await expect(row(tasks, 'Feed the cat')).toHaveAttribute('aria-selected', 'true');
});

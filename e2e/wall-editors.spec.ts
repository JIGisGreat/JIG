/* Editors that change the setup are view-only on a wall display
   (docs/editors/dashboard/wall-display.md#editors-on-a-wall): Home with a node editor, a File
   Browser and Tasks in area widgets. The node editor can't add, delete or run, the File Browser
   can't delete or rename, Tasks still ticks, and on the desktop the same node editor still edits. A
   Widget editor's browser and a chat's widget offer nothing that changes widgets or assets on a
   wall, as they do on the desktop. */

import { expect, test } from './fixtures.ts';
import type { APIRequestContext, Locator, Page } from '@playwright/test';

const category = async (request: APIRequestContext, id: string) => {
	const { lists } = (await (await request.get('/api/tasks')).json()) as { lists: { tasks: { id: string; category: string }[] }[] };
	return lists.flatMap((l) => l.tasks).find((tk) => tk.id === id)?.category ?? 'gone';
};

/** Home with the three area widgets. */
async function setUp(request: APIRequestContext) {
	const area = (type: string, spaces: Record<string, unknown>) => ({ type, spaces, settings: {} });
	const placements = [
		{ id: 'node', source: 'area', x: 0, y: 0, w: 6, h: 6, area: area('node', { node: { workflow: 'default-text-basics', toolbar: false, sidebar: false, tab: 'node' } }) },
		{ id: 'files', source: 'area', x: 6, y: 0, w: 6, h: 6, area: area('files', {}) },
		{ id: 'tasks', source: 'area', x: 0, y: 6, w: 12, h: 5, area: area('tasks', { tasks: { lists: false, sidebar: false } }) }
	];
	const patched = await request.patch('/api/dashboards/home', { data: { placements } });
	expect(patched.ok(), await patched.text()).toBe(true);
}

/** The node editor widget's nodes, framed so every one is drawn. */
async function framed(page: Page, node: Locator) {
	const nodes = node.locator('.svelte-flow__node');
	await expect(nodes.first()).toBeVisible({ timeout: 15000 });
	await node.locator('.svelte-flow__pane').hover();
	await page.keyboard.press('Home');
	return nodes;
}

test('a wall’s node editor and File Browser are view-only, and Tasks still ticks', async ({ page, request }) => {
	await setUp(request);
	await page.request.put('/api/files/text', { data: { path: 'Fridge list.txt', text: 'Milk\n', overwrite: true } });
	const task = await (await request.post('/api/tasks', { data: { title: 'Water the plants' } })).json();
	await page.goto('/full/home');
	const wall = page.locator('[data-area="wall"]');

	// The node editor shows the graph, read only.
	const node = wall.locator('[data-area="wall~home~node"]');
	const nodes = await framed(page, node);
	await expect(node.getByText('On a wall display: view only')).toBeVisible();
	const count = await nodes.count();
	expect(count).toBeGreaterThan(0);
	await expect(node.getByRole('button', { name: 'Add', exact: true })).toBeDisabled();
	await expect(node.getByRole('button', { name: 'Run', exact: true })).toHaveCount(0);

	// Its right-click offers no run, and Delete does nothing.
	await nodes.first().click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Run to Here' })).toHaveCount(0);
	await expect(page.getByRole('menuitem', { name: 'Delete X', exact: true })).toBeDisabled();
	await page.keyboard.press('Escape');

	// Keys: Shift+A opens no Add menu, X deletes nothing, Ctrl+Enter runs nothing.
	await nodes.first().click();
	await node.locator('.svelte-flow__pane').hover();
	await page.keyboard.press('Shift+A');
	await expect(page.getByRole('menu')).toHaveCount(0);
	await page.keyboard.press('x');
	await page.keyboard.press('Delete');
	await page.keyboard.press('Control+Enter');
	await expect(page.getByText("Workflows can't be run from a wall display's node editor.")).toBeVisible();
	await expect(nodes).toHaveCount(count);

	// The File Browser browses, but neither deletes nor renames, by a key or its right-click.
	const files = wall.locator('[data-area="wall~home~files"]');
	const file = files.getByRole('option', { name: /Fridge list\.txt/ });
	await file.click();
	await page.keyboard.press('Delete');
	await page.keyboard.press('F2');
	await expect(page.getByRole('dialog')).toHaveCount(0);
	await expect(files.getByRole('textbox', { name: 'New name' })).toHaveCount(0);
	await file.click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Copy Path' })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: /^Delete/ })).toHaveCount(0);
	await expect(page.getByRole('menuitem', { name: /^Rename/ })).toHaveCount(0);
	await page.keyboard.press('Escape');
	await expect(files.getByRole('button', { name: 'New folder' })).toHaveCount(0);
	await expect(file).toBeVisible();

	// Tasks is everyday: ticking still works.
	const tasks = wall.locator('[data-area="wall~home~tasks"]');
	await tasks.locator('label', { has: page.getByRole('checkbox', { name: 'Mark it done' }) }).click();
	await expect.poll(() => category(request, task.id)).toBe('done');
});

test('on the desktop the same dashboard’s node editor still edits', async ({ page, request }) => {
	await setUp(request);
	await page.goto('/');
	const node = page.locator('[data-area$="~home~node"]');
	const nodes = await framed(page, node);
	await expect(node.getByText('On a wall display: view only')).toHaveCount(0);
	const count = await nodes.count();
	await expect(node.getByRole('button', { name: 'Add', exact: true })).toBeEnabled();
	await nodes.first().click();
	await node.locator('.svelte-flow__pane').hover();
	await page.keyboard.press('x');
	await expect(nodes).toHaveCount(count - 1);
});

const ORDER = { name: 'Order', components: [{ id: 't', type: 'text', props: { text: { kind: 'static', value: 'Pick a size' } } }] };

/** Home with a Widget editor showing a widget of the user's, and a Chat whose message has an agent's widget. */
async function setUpWidgets(request: APIRequestContext) {
	const fridge = (await (await request.post('/api/layouts', { data: { name: 'Fridge Card', components: [{ id: 't', type: 'text', props: { text: { kind: 'static', value: 'Milk' } } }] } })).json()) as { key: string };
	const chat = await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Ordering' } })).json();
	await request.post(`/api/chats/${chat.id}/messages`, { data: { role: 'user', content: 'What size?' } });
	await request.post(`/api/chats/${chat.id}/widgets`, { data: { layout: ORDER } });
	const area = (type: string, spaces: Record<string, unknown>) => ({ type, spaces, settings: {} });
	const placements = [
		{ id: 'widget', source: 'area', x: 0, y: 0, w: 6, h: 6, area: area('widgetview', { widgetview: { widget: fridge.key, values: {}, sidebar: false } }) },
		{ id: 'chat', source: 'area', x: 6, y: 0, w: 6, h: 8, area: area('chat', { chat: { chat: chat.id, sidebar: false } }) }
	];
	const patched = await request.patch('/api/dashboards/home', { data: { placements } });
	expect(patched.ok(), await patched.text()).toBe(true);
}

/** What the Widget editor's browser and the chat's widget offer, right-clicked. */
async function offered(page: Page, widget: Locator, chat: Locator) {
	await widget.getByRole('button', { name: /^Browse widgets$/i }).click();
	await page.getByRole('menuitem', { name: /^Fridge Card/ }).click({ button: 'right' });
	const browser = { mark: page.getByRole('menuitem', { name: 'Mark as Asset' }), duplicate: page.getByRole('menuitem', { name: 'Duplicate' }), del: page.getByRole('menuitem', { name: 'Delete' }), rename: page.getByRole('menuitem', { name: 'Rename' }) };
	return { browser, chatWidget: chat.locator('.mw') };
}

test('a wall’s Widget editor and chat widgets offer no Duplicate, Delete, Mark as Asset or Keep as Widget', async ({ page, request }) => {
	await setUpWidgets(request);
	await page.goto('/full/home');
	const wall = page.locator('[data-area="wall"]');
	const widget = wall.locator('[data-area="wall~home~widget"]');
	const chat = wall.locator('[data-area="wall~home~chat"]');
	await expect(widget.getByText('Milk')).toBeVisible();
	await expect(chat.getByText('Pick a size')).toBeVisible();

	const { browser, chatWidget } = await offered(page, widget, chat);
	await expect(page.getByRole('menuitem', { name: /^Fridge Card/ })).toBeVisible();
	for (const item of Object.values(browser)) await expect(item).toHaveCount(0);
	await page.keyboard.press('Escape');
	await page.keyboard.press('Escape');

	await chatWidget.hover();
	await expect(chatWidget.getByRole('button', { name: 'Widget' })).toHaveCount(0);
	await chatWidget.click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Keep as Widget' })).toHaveCount(0);
	await expect(page.getByRole('menuitem', { name: 'Mark as Asset' })).toHaveCount(0);
});

test('on the desktop the same Widget editor and chat widget still offer them', async ({ page, request }) => {
	await setUpWidgets(request);
	await page.goto('/');
	const widget = page.locator('[data-area$="~home~widget"]');
	const chat = page.locator('[data-area$="~home~chat"]');
	await expect(widget.getByText('Milk')).toBeVisible();
	await expect(chat.getByText('Pick a size')).toBeVisible();

	const { browser, chatWidget } = await offered(page, widget, chat);
	await expect(browser.mark).toBeEnabled();
	await expect(browser.duplicate).toBeEnabled();
	await expect(browser.del).toBeEnabled();
	await page.keyboard.press('Escape');
	await page.keyboard.press('Escape');

	await chatWidget.hover();
	await chatWidget.getByRole('button', { name: 'Widget' }).click();
	await expect(page.getByRole('menuitem', { name: 'Keep as Widget' })).toBeEnabled();
	await expect(page.getByRole('menuitem', { name: 'Mark as Asset' })).toBeEnabled();
});

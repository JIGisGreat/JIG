/* What's drawn of long lists, and of a graph (S13): only what's in view, and more as it's
   scrolled to. */

import { expect, openLayout, overCanvas, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

async function showEditor(page: Page, editor: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: editor, exact: true }).click();
	await expect(page.getByRole('toolbar', { name: `${editor} header` })).toBeVisible();
}

test('the node editor draws only the nodes in view, and Home brings back every one', async ({ page, request }) => {
	await openLayout(page);
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const all = doc.groups.root.nodes.length;
	const nodes = page.locator('.svelte-flow__node');
	await expect(nodes).toHaveCount(all);

	// Zoomed in on one corner, the rest aren't drawn.
	await overCanvas(page, 40, 40);
	for (let i = 0; i < 12; i++) await page.mouse.wheel(0, -300);
	await expect.poll(() => nodes.count()).toBeLessThan(all);

	await page.keyboard.press('Home');
	await expect(nodes).toHaveCount(all);
});

test('the Info editor draws the log entries in view, following the newest (H45)', async ({ page, request }) => {
	// Delete Everything keeps the log: each prompt made is an entry of its own.
	for (let i = 0; i < 300; i++) {
		const res = await request.post('/api/prompts', { data: { name: `Entry ${String(i).padStart(3, '0')}`, template: 'x' } });
		expect(res.ok()).toBe(true);
	}
	// Results among them, taller than the rest: rows measured as they're drawn move the end.
	const basics = await (await request.get('/api/workflows/default-text-basics')).json();
	expect((await request.post('/api/run', { data: { workflow: basics, count: 100 } })).ok()).toBe(true);
	const done = ['succeeded', 'failed', 'cancelled'];
	await expect.poll(async () => ((await (await request.get('/api/queue')).json()).runs as { status: string }[]).filter((r) => !done.includes(r.status)).length).toBe(0);
	await openLayout(page);
	const log = page.getByRole('log');
	const rows = log.locator('.ie-row');
	await expect(rows.filter({ hasText: 'Results of “Text Basics”' }).last()).toBeInViewport();
	expect(await rows.count()).toBeLessThan(150);
	// New entries are followed, however the rows' heights move the end.
	for (const n of ['A', 'B', 'C']) {
		await request.post('/api/prompts', { data: { name: `Entry ${n}`, template: 'x' } });
		await expect(rows.filter({ hasText: `Entry ${n}` })).toBeInViewport();
	}

	// Scrolled up by the user, it stays there as rows are drawn and entries come.
	await log.hover();
	await page.mouse.wheel(0, -1e6);
	await expect(rows.first()).toBeInViewport();
	await expect(rows.filter({ hasText: 'Entry C' })).toHaveCount(0);
	await request.post('/api/prompts', { data: { name: 'Entry 300', template: 'x' } });
	await expect(rows.first()).toBeInViewport();
	await expect(rows.filter({ hasText: 'Entry 300' })).toHaveCount(0);
});

test('a long task list draws the rows in view, and more as it scrolls', async ({ page, request }) => {
	for (let i = 0; i < 300; i++) {
		const res = await request.post('/api/tasks', { data: { title: `Task ${String(i).padStart(3, '0')}` } });
		expect(res.ok()).toBe(true);
	}
	await showEditor(page, 'Tasks');
	const rows = page.getByRole('treeitem');
	await expect(rows.first()).toBeVisible();
	const titles = async () => new Set(await rows.allInnerTexts());
	const top = await titles();
	expect(top.size).toBeLessThan(150);

	await page.locator('.te-scroll').evaluate((el) => (el.scrollTop = el.scrollHeight));
	await expect.poll(async () => [...(await titles())].some((t) => top.has(t))).toBe(false);
	expect((await titles()).size).toBeLessThan(150);
	// What's drawn at the end works as any row does: F2 renames it.
	const last = rows.last();
	await last.click();
	await page.keyboard.press('F2');
	await page.getByRole('tree', { name: 'Tasks' }).getByRole('textbox', { name: 'Title' }).fill('Renamed at the end');
	await page.keyboard.press('Enter');
	await expect(page.getByRole('treeitem', { name: /Renamed at the end/ })).toBeVisible();

	// Down moves the selection past what was drawn, and the list follows it.
	await page.locator('.te-scroll').evaluate((el) => (el.scrollTop = 0));
	await rows.first().click();
	for (let i = 0; i < 80; i++) await page.keyboard.press('ArrowDown');
	await expect(page.locator('[role="treeitem"][aria-selected="true"]')).toBeInViewport();
});

test('a long chat draws its latest messages, and earlier ones as it scrolls up, keeping its place', async ({ page, request }) => {
	const chat = await (await request.post('/api/chats', { data: { agent: 'assistant', title: 'Long chat' } })).json();
	for (let i = 0; i < 60; i++) {
		await request.post(`/api/chats/${chat.id}/messages`, { data: { role: 'user', content: `Question ${i}` } });
		await request.post(`/api/chats/${chat.id}/messages`, { data: { role: 'assistant', content: `Answer ${i}.` } });
	}
	await showEditor(page, 'Chat');
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: /Long chat/ }).click();
	await expect(page.getByText('Answer 59.', { exact: true })).toBeVisible();
	// The latest 40.
	await expect(page.getByText(/^Question \d+$/)).toHaveCount(20);
	await expect(page.getByText('Question 40', { exact: true })).toBeAttached();
	await expect(page.getByText('Answer 39.', { exact: true })).not.toBeAttached();

	// Scrolled to the top: more are drawn above, and what was at the top stays where it was.
	const scroller = page.locator('.ce-scroll');
	const first = page.getByText('Question 40', { exact: true });
	await scroller.evaluate((el) => (el.scrollTop = 0));
	await expect(page.getByText('Answer 39.', { exact: true })).toBeAttached();
	const box = (await first.boundingBox())!;
	const view = (await scroller.boundingBox())!;
	expect(box.y).toBeGreaterThanOrEqual(view.y - 1);
	expect(box.y).toBeLessThan(view.y + view.height);

	// And on up to the first.
	await expect(async () => {
		await scroller.evaluate((el) => (el.scrollTop = 0));
		await expect(page.getByText('Question 0', { exact: true })).toBeAttached({ timeout: 500 });
	}).toPass();

	// Far up, a button scrolls back to the latest, then draws only the latest 40 again.
	const jump = page.getByRole('button', { name: 'Jump to the latest message' });
	await jump.click();
	await expect(page.getByText('Answer 59.', { exact: true })).toBeInViewport();
	await expect(page.getByText('Answer 39.', { exact: true })).not.toBeAttached();
	await expect(jump).toBeHidden();
});

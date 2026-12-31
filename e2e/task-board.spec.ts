/* The Tasks board with a long column (docs/editors/tasks.md#the-tasks): only the cards in view
   are drawn, the column scrolls to its last, the arrow keys bring the selected card into view,
   and a card from far down is dragged to another column (H193). */

import type { APIRequestContext } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const statusOf = async (request: APIRequestContext, title: string) =>
	((await (await request.get('/api/tasks')).json()).lists as { tasks: { title: string; status: string }[] }[])
		.flatMap((l) => l.tasks).find((t) => t.title === title)?.status;

test('a long column draws only its cards in view, scrolls to its last and drags it far (H193)', async ({ page, request }) => {
	await request.post('/api/tasks', { data: Array.from({ length: 400 }, (_, i) => ({ title: `Chore ${i}` })) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('toolbar', { name: 'Tasks header' }).getByText('Board', { exact: true }).click();

	const todo = page.getByRole('list', { name: 'To Do' });
	await expect(todo.getByText('Chore 0', { exact: true })).toBeVisible();
	await expect(todo.locator('.kk-header')).toContainText('400');
	// Only a screenful or so, of the 400.
	expect(await todo.locator('.kc-root').count()).toBeLessThan(100);

	// Scrolled to its end, the last card is drawn; chosen, then the column scrolled back up, Up
	// brings the one before it into view.
	const scroll = (to: 'top' | 'end') =>
		todo.locator('.kk-cards').evaluate((el, to) => { el.scrollTop = to === 'top' ? 0 : el.scrollHeight; }, to);
	await scroll('end');
	const last = todo.locator('.kc-root').filter({ hasText: 'Chore 399' });
	await expect(last).toBeInViewport();
	await last.click();
	await expect(last).toHaveClass(/kc-selected/);
	await scroll('top');
	await expect(todo.getByText('Chore 0', { exact: true })).toBeVisible();
	await page.keyboard.press('ArrowUp');
	await expect(todo.locator('.kc-root').filter({ hasText: 'Chore 398' })).toBeInViewport();
	await expect(todo.locator('.kc-root').filter({ hasText: 'Chore 398' })).toHaveClass(/kc-selected/);

	// Dragged from far down to Doing: it takes Doing's status.
	await scroll('end');
	const doing = page.getByRole('list', { name: 'Doing' });
	await todo.locator('.kc-root').filter({ hasText: 'Chore 399' }).dragTo(doing);
	await expect(doing.getByText('Chore 399', { exact: true })).toBeVisible();
	await expect.poll(() => statusOf(request, 'Chore 399')).toBe('doing');
	await expect(todo.locator('.kk-header')).toContainText('399');

	// Right-click on a card drawn after scrolling still offers its menu.
	await todo.locator('.kc-root').filter({ hasText: 'Chore 398' }).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Status' })).toBeVisible();
});

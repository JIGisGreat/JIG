/* What's done on a wall display is easy to take back (docs/editors/dashboard/wall-display.md):
   a toast with Undo after each step, Ctrl+Z, and deletes that ask first. Home's Tasks widget. */

import { expect, test } from './fixtures.ts';
import type { APIRequestContext } from '@playwright/test';

const category = async (request: APIRequestContext, id: string) => {
	const { lists } = (await (await request.get('/api/tasks')).json()) as { lists: { tasks: { id: string; category: string }[] }[] };
	return lists.flatMap((l) => l.tasks).find((tk) => tk.id === id)?.category ?? 'gone';
};

test('a wall shows a toast to undo each step, takes Ctrl+Z, and asks before deleting', async ({ page, request }) => {
	const task = await (await request.post('/api/tasks', { data: { title: 'Water the plants' } })).json();
	await page.goto('/full/home');
	const wall = page.locator('[data-area="wall"]');
	await expect(wall.getByText('Water the plants')).toBeVisible({ timeout: 15000 });
	// The check box's input is hidden under its box: the label is what's clicked.
	const tick = () => wall.locator('label', { has: page.getByRole('checkbox', { name: 'Mark it done' }) }).click();

	// Ticked, the toast names the step; its Undo opens the task again.
	await tick();
	// A toast replaced fades out inert: only the live ones count.
	const toasts = (text: string) => page.locator('[role="status"]:not([inert])').filter({ hasText: text });
	const toast = toasts('Complete Task');
	await expect(toast).toBeVisible();
	await expect.poll(() => category(request, task.id)).toBe('done');
	await toast.getByRole('button', { name: 'Undo' }).click();
	await expect.poll(() => category(request, task.id)).toBe('open');
	await expect(wall.getByRole('checkbox', { name: 'Mark it done' })).not.toBeChecked();
	// The undo's toast takes the step's place, with Redo.
	await expect(toasts('Undo Complete Task')).toBeVisible();
	await expect(toast).toHaveCount(1);

	// Ticked again, Ctrl+Z undoes it.
	await tick();
	await expect.poll(() => category(request, task.id)).toBe('done');
	await page.keyboard.press('Control+z');
	await expect.poll(() => category(request, task.id)).toBe('open');
	// Redo waits for the undo to have finished, as its toast says.
	await expect(toasts('Undo Complete Task')).toBeVisible();
	await page.keyboard.press('Control+Shift+z');
	await expect.poll(() => category(request, task.id)).toBe('done');

	// Deleting asks first: Cancel keeps it, Delete deletes it.
	const remove = async () => {
		await wall.getByText('Water the plants').click({ button: 'right' });
		await page.getByRole('menuitem', { name: 'Delete' }).click();
	};
	const asking = page.getByRole('dialog', { name: 'Delete “Water the plants”?' });
	await remove();
	await expect(asking).toBeVisible();
	await asking.getByRole('button', { name: 'Cancel' }).click();
	await expect(asking).toHaveCount(0);
	expect(await category(request, task.id)).toBe('done');
	await expect(wall.getByText('Water the plants')).toBeVisible();
	await remove();
	await asking.getByRole('button', { name: 'Delete' }).click();
	await expect.poll(() => category(request, task.id)).toBe('gone');
	await expect(toasts('Delete Task')).toBeVisible();
});

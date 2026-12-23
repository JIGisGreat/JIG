/* The one time picker (the design system's TimePicker): typed in as people write times or picked
   from its hours and its minutes every 5, wherever a time is set; and the date picker beside it,
   zoomed out to a year's months and a decade's years (E93). */

import type { Page } from '@playwright/test';
import { addNode, expect, openLayout, test } from './fixtures.ts';

const createTask = (page: Page) => page.locator('.svelte-flow__node').filter({ hasText: 'Create Task' });
const hours = (page: Page) => page.getByRole('listbox', { name: 'Hours' });
const minutes = (page: Page) => page.getByRole('listbox', { name: 'Minutes' });

test("Create Task's Due picks a time beside its calendar, keeping the day", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Create Task');
	const due = createTask(page).getByRole('textbox', { name: 'Due' });

	await due.fill('2026-10-06');
	await createTask(page).getByRole('button', { name: 'Choose Due time' }).click();
	// An hour leaves the lists open for the minute, which keeps the time.
	await hours(page).getByRole('option', { name: '09' }).click();
	await expect(due).toHaveValue('2026-10-06');
	await minutes(page).getByRole('option', { name: '30' }).click();
	await expect(due).toHaveValue('2026-10-06T09:30');
	await expect(minutes(page)).toBeHidden();
	// The lists open on the time there.
	await createTask(page).getByRole('button', { name: 'Choose Due time' }).click();
	await expect(hours(page).getByRole('option', { name: '09' })).toHaveAttribute('aria-selected', 'true');
	await expect(minutes(page).getByRole('option', { name: '30' })).toHaveAttribute('aria-selected', 'true');
});

test("the Tasks sidebar's due time is typed as people write it, or picked", async ({ page, request }) => {
	const task = await (await request.post('/api/tasks', { data: { title: 'Call the bank', due: '2026-10-06' } })).json();
	await request.post('/api/tasks', { data: { title: 'Pay the rent', due: '2026-10-09T08:15' } });
	const dueOf = async () => (await (await request.get(`/api/tasks/${task.id}`)).json()).due;
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('treeitem', { name: /Call the bank/ }).click();
	const time = page.getByRole('complementary', { name: 'Task' }).getByRole('combobox', { name: 'Due time' });

	await time.fill('5:30 pm');
	await time.press('Enter');
	await expect.poll(dueOf).toBe('2026-10-06T17:30');

	// Down from what's there goes 5 minutes on.
	await time.click();
	await time.press('ArrowDown');
	await time.press('Enter');
	await expect.poll(dueOf).toBe('2026-10-06T17:35');

	// What isn't a time is put back.
	await time.fill('soon');
	await time.press('Enter');
	await expect(time).toHaveValue('17:35');

	// A change from elsewhere while typing shows, keeping what's typed and the one field: it was
	// drawn again, the old one kept while its list faded (B73), counted as the page changes.
	await page.evaluate(() => {
		const count = () => document.querySelectorAll('input[aria-label="Due time"]').length;
		const w = window as unknown as { mostDueTimes: number };
		w.mostDueTimes = count();
		new MutationObserver(() => (w.mostDueTimes = Math.max(w.mostDueTimes, count()))).observe(document.body, { childList: true, subtree: true });
	});
	await time.fill('soo');
	await request.patch('/api/tasks', { data: [{ id: task.id, due: '2026-10-07T08:15' }] });
	await expect(page.getByRole('complementary', { name: 'Task' }).getByRole('combobox', { name: /^Due: Oct 7\b/ })).toBeVisible();
	expect(await page.evaluate(() => (window as unknown as { mostDueTimes: number }).mostDueTimes)).toBe(1);
	await expect(time).toHaveValue('soo');
	await time.press('Enter');
	await expect(time).toHaveValue('08:15');

	// Another task shows its own time, not one typed in the last, which leaving the field kept
	// there: both were 08:15, so the field wasn't told of a change (B76).
	await time.fill('9');
	await page.getByRole('treeitem', { name: /Pay the rent/ }).click();
	await expect.poll(dueOf).toBe('2026-10-07T09:00');
	await expect(time).toHaveValue('08:15');
});

test("an automation's At takes its day from a calendar and its time from the time picker", async ({ page, request }) => {
	const made = await (
		await request.post('/api/automations', {
			data: { name: 'Morning', target: { workflow: 'default-text-basics' }, triggers: [{ repeat: 'once', at: '2026-12-01T08:00' }] }
		})
	).json();
	const atOf = async () => (await (await request.get(`/api/automations/${made.id}`)).json()).triggers[0].at;
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Automations', exact: true }).click();
	await page.getByText('Morning', { exact: true }).first().click();

	const time = page.getByRole('combobox', { name: 'At time' });
	await expect(time).toHaveValue('08:00');
	await time.fill('9am');
	await time.press('Enter');
	await expect.poll(atOf).toMatch(/^2026-12-01T09:00/);
});

test("Create Task's calendar zooms out to a decade's years and back in by the keys (E93)", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Create Task');
	const due = createTask(page).getByRole('textbox', { name: 'Due' });
	await due.fill('2026-10-20T17:00');
	await createTask(page).getByRole('button', { name: 'Choose Due', exact: true }).click();
	const picker = page.getByRole('dialog', { name: 'Date picker' });
	await expect(picker.getByRole('button', { name: 'October 20, 2026' })).toBeFocused();
	await picker.getByRole('button', { name: 'October 2026: choose a month' }).click();
	await picker.getByRole('button', { name: '2026: choose a year' }).click();
	await expect(picker).toContainText('2020–2029');
	await expect(picker.getByRole('button', { name: '2026', exact: true })).toBeFocused();
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await expect(picker).toContainText('2030–2039'); // on into the next decade
	await page.keyboard.press('Enter');
	await picker.getByRole('button', { name: 'February 2030' }).click();
	await picker.getByRole('button', { name: 'February 3, 2030' }).click();
	await expect(due).toHaveValue('2030-02-03T17:00');
});

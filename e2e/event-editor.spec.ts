/* The Event editor (docs/editors/event.md): one event, shown from the Calendar editor: its
   description formatted and edited, a series' occurrences, the pin, and opening it in the
   pop-up when no Event editor shows it. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const pad = (n: number) => String(n).padStart(2, '0');
const dayText = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const TODAY = dayText(new Date());

/** A Calendar editor showing Schedule, from today. */
async function openCalendar(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Calendar', exact: true }).click();
	const area = page.getByRole('region', { name: 'Calendar', exact: true });
	await area.hover();
	await page.keyboard.press('4');
	return area;
}

const item = (area: ReturnType<Page['getByRole']>, title: string) => area.locator('[data-key]').filter({ hasText: title }).first();

/** Click an event in the Calendar, then close its card, drawn at the pointer: low in the area
    (where the list puts it depends on the hour, between Clear Temporary Chats' runs), it covered
    the Event editor's buttons below. */
async function choose(area: ReturnType<Page['getByRole']>, title: string) {
	await item(area, title).click();
	const card = area.page().getByRole('dialog', { name: title });
	await card.getByRole('button', { name: 'Close' }).click();
	await expect(card).toBeHidden();
}

test('an event chosen in Calendar shows in an Event editor, which can keep its own', async ({ page, request }) => {
	await request.post('/api/calendar-events', {
		data: { title: 'Planning', start: `${TODAY}T23:00`, end: `${TODAY}T23:30`, location: 'Room 4', description: 'Bring **notes**' }
	});
	await request.post('/api/calendar-events', { data: { title: 'Standup', start: `${TODAY}T22:00`, end: `${TODAY}T22:15`, repeat: 'FREQ=DAILY' } });

	const area = await openCalendar(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Event', exact: true }).click();
	const ev = page.getByRole('region', { name: 'Event', exact: true });
	await expect(ev.getByText('No event chosen.')).toBeVisible();

	// Chosen in the Calendar, it shows: its title, where, and its description as Markdown.
	await choose(area, 'Planning');
	await expect(ev.getByRole('heading')).toHaveText('Planning');
	await expect(ev.getByText('Room 4')).toBeVisible();
	await expect(ev.locator('.ed-text strong')).toHaveText('notes');

	// The description edited here is saved, and undone as one step.
	await ev.getByRole('button', { name: 'Edit', exact: true }).click();
	await ev.getByRole('textbox', { name: 'Description' }).fill('- Budget\n- Dates');
	await ev.getByRole('textbox', { name: 'Description' }).press('Control+Enter');
	await expect(ev.locator('.ed-text li')).toHaveCount(2);
	await ev.hover();
	await page.keyboard.press('Control+z');
	await expect(ev.locator('.ed-text strong')).toHaveText('notes');

	// Kept here, it stays when another is chosen; a series shows its next occurrences.
	await page.getByRole('button', { name: 'Keep this event here' }).click();
	await choose(area, 'Standup');
	await expect(ev.getByRole('heading')).toHaveText('Planning');
	await page.getByRole('button', { name: 'Keep this event here' }).click();
	await expect(ev.getByRole('heading')).toHaveText('Standup');
	await expect(ev.getByText('Daily', { exact: true })).toBeVisible();
	const rows = ev.locator('.eo-row');
	await expect(rows).toHaveCount(8);
	await expect(rows.first()).toContainText('Shown');
	// Following an occurrence shows it, and The Series its event.
	await rows.nth(1).click();
	await expect(rows.nth(1)).toContainText('Shown');
	// Its title changed in the sidebar asks which; This Event renames only it.
	const title = ev.page().getByRole('complementary', { name: 'Sidebar' }).getByRole('textbox', { name: 'Title' });
	await title.fill('Standup, longer');
	await title.press('Enter');
	const ask = page.getByRole('alertdialog').or(page.getByRole('dialog', { name: 'Change a repeating event' }));
	await ask.getByRole('button', { name: 'Change' }).click();
	await expect(ev.getByRole('heading')).toHaveText('Standup, longer');
	await ev.getByRole('button', { name: 'The series' }).click();
	await expect(ev.getByRole('heading')).toHaveText('Standup');
	await expect.poll(() => page.evaluate(() => document.querySelector('.eo-row.is-shown'))).toBeNull();
});

test('double-clicking an event with no Event editor opens one in a pop-up, HTML framed', async ({ page, request }) => {
	await request.post('/api/calendar-events', {
		data: { title: 'Board meeting', start: `${TODAY}T23:00`, end: `${TODAY}T23:45`, description: '<p>Quarterly <b>review</b></p>' }
	});
	const area = await openCalendar(page);
	await item(area, 'Board meeting').dblclick();
	const popup = page.getByRole('dialog', { name: 'Event' });
	await expect(popup.getByRole('region', { name: 'Event', exact: true }).getByRole('heading')).toHaveText('Board meeting');
	// The Calendar area is still there.
	await expect(page.getByRole('toolbar', { name: 'Calendar header' })).toBeVisible();
	// Its HTML is the engine's page in a sandboxed frame, where nothing runs (`test_reminders.py`
	// checks the page's policy).
	const frame = popup.frameLocator('iframe[title="The description"]');
	await expect(frame.locator('b')).toHaveText('review');
	await expect(popup.locator('iframe[title="The description"]')).toHaveAttribute('sandbox', 'allow-popups allow-popups-to-escape-sandbox');
});

test('a field clicked on the page, or given Enter, is focused in the sidebar (E103)', async ({ page, request }) => {
	await request.post('/api/calendar-events', { data: { title: 'Planning', start: `${TODAY}T23:00`, end: `${TODAY}T23:30`, location: 'Room 4' } });
	const area = await openCalendar(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Event', exact: true }).click();
	const ev = page.getByRole('region', { name: 'Event', exact: true });
	await choose(area, 'Planning');
	await expect(ev.getByRole('heading')).toHaveText('Planning');
	const sidebar = page.locator('[data-area]').filter({ has: ev }).getByRole('complementary', { name: 'Sidebar' });

	// Closed, a click on the location opens it and puts the caret in Location.
	await ev.hover();
	await page.keyboard.press('n');
	await expect(sidebar).toBeHidden();
	await ev.getByRole('button', { name: 'Room 4' }).click();
	await expect(sidebar.getByRole('textbox', { name: 'Location' })).toBeFocused();

	// By keyboard: the title focused and Enter goes to Title.
	await ev.getByRole('heading').getByRole('button').focus();
	await page.keyboard.press('Enter');
	await expect(sidebar.getByRole('textbox', { name: 'Title' })).toBeFocused();
});

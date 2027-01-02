/* The Calendar editor (docs/editors/calendar.md): events, tasks due and automations' runs shown
   in its views; made by dragging, moved, undone; searched; years of events stepped through;
   a reminder's toast, whose Open shows its event in an Event editor; and a deleted calendar
   brought back by undo, its events whole. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const pad = (n: number) => String(n).padStart(2, '0');
const dayText = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const TODAY = dayText(new Date());

async function openCalendar(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Calendar', exact: true }).click();
	const area = page.getByRole('region', { name: 'Calendar', exact: true });
	await expect(area).toBeVisible();
	return area;
}

const events = async (page: Page, start: string, end: string) =>
	(await (await page.request.get(`/api/calendar-events?start=${start}&end=${end}`)).json()).events as { id: string; title: string; start: string; end: string }[];

test('events show by the hour, are made by dragging, moved and undone', async ({ page, request }) => {
	// Clear Temporary Chats' coming hourly runs would be under the drag at 14:00.
	await request.delete('/api/automations/clear-temporary-chats');
	await request.post('/api/calendars', { data: { name: 'Work' } });
	await request.post('/api/calendar-events', { data: { calendar: 'Work', title: 'Standup', start: `${TODAY}T10:00`, end: `${TODAY}T11:00` } });
	await request.post('/api/tasks', { data: { title: 'Send the report', due: TODAY } });
	const area = await openCalendar(page);

	const standup = area.locator('[data-key]').filter({ hasText: 'Standup' }).last();
	await expect(standup).toBeVisible();
	// A task due today is in the all-day row, with its check box.
	await expect(area.locator('.tg-allday').getByText('Send the report')).toBeVisible();

	// Dragged an hour down, it starts at 11.
	const column = area.locator(`.tg-col[data-day="${TODAY}"]`);
	const col = (await column.boundingBox())!;
	const hour = col.height / 24;
	const box = (await standup.boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + 6);
	await page.mouse.down();
	await page.mouse.move(box.x + box.width / 2, box.y + 6 + hour / 2, { steps: 4 });
	await page.mouse.move(box.x + box.width / 2, box.y + 6 + hour, { steps: 4 });
	await page.mouse.up();
	await expect.poll(async () => (await events(page, TODAY, TODAY)).find((e) => e.title === 'Standup')?.start).toBe(`${TODAY}T11:00`);

	// Undone, it's back at 10.
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await events(page, TODAY, TODAY)).find((e) => e.title === 'Standup')?.start).toBe(`${TODAY}T10:00`);

	// Dragging across 14:00 to 15:00 asks for a title and makes it there.
	await page.mouse.move(col.x + col.width / 2, col.y + hour * 14 + 2);
	await page.mouse.down();
	await page.mouse.move(col.x + col.width / 2, col.y + hour * 14.5, { steps: 4 });
	await page.mouse.move(col.x + col.width / 2, col.y + hour * 15 - 2, { steps: 4 });
	await page.mouse.up();
	const card = page.getByRole('dialog', { name: 'New event' });
	await card.getByRole('textbox', { name: 'Title' }).fill('Review');
	await card.getByRole('textbox', { name: 'Title' }).press('Enter');
	await expect.poll(async () => (await events(page, TODAY, TODAY)).find((e) => e.title === 'Review')?.start).toBe(`${TODAY}T14:00`);
	await expect(area.locator('[data-key]').filter({ hasText: 'Review' }).last()).toBeVisible();

	// An event's card closes as the display changes, rather than staying where it was (QA-177).
	await area.locator('[data-key]').filter({ hasText: 'Standup' }).last().click();
	await expect(page.getByRole('dialog', { name: 'Standup' })).toBeVisible();
	// Month and Schedule show them too, and search finds one. Hovered at a corner, as the card
	// may cover the middle at some hours of the day.
	await area.hover({ position: { x: 8, y: 8 } });
	await page.keyboard.press('3');
	await expect(page.getByRole('dialog', { name: 'Standup' })).toHaveCount(0);
	await expect(area.locator('.mg').getByText('Review')).toBeVisible();
	await page.keyboard.press('4');
	await expect(area.locator('.sl').getByText('Standup')).toBeVisible();
	await page.getByRole('searchbox', { name: 'Search events' }).fill('revi');
	await expect(area.locator('.sl').getByText('Review')).toBeVisible();
	await expect(area.locator('.sl').getByText('Standup')).toHaveCount(0);
});

test('a repeating event asks which, and years of events step quickly', async ({ page, request }) => {
	const cal = await (await request.post('/api/calendars', { data: { name: 'Years' } })).json();
	// Three years of a meeting every day, and a single event on each day.
	const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//JIG//test//EN'];
	const first = new Date();
	first.setFullYear(first.getFullYear() - 2);
	for (let i = 0; i < 365 * 3; i++) {
		const d = new Date(first.getFullYear(), first.getMonth(), first.getDate() + i);
		const s = dayText(d).replaceAll('-', '');
		lines.push('BEGIN:VEVENT', `UID:one-${i}@jig`, `DTSTAMP:${s}T000000Z`, `DTSTART:${s}T150000`, `DTEND:${s}T160000`, `SUMMARY:Item ${i}`, 'END:VEVENT');
	}
	const s0 = dayText(first).replaceAll('-', '');
	lines.push('BEGIN:VEVENT', 'UID:standup@jig', `DTSTAMP:${s0}T000000Z`, `DTSTART:${s0}T090000`, `DTEND:${s0}T093000`, 'RRULE:FREQ=DAILY', 'SUMMARY:Daily standup', 'END:VEVENT', 'END:VCALENDAR');
	const imported = await request.post(`/api/calendars/${cal.id}/import`, { data: { text: lines.join('\r\n') } });
	expect(imported.ok()).toBe(true);

	const area = await openCalendar(page);
	await area.hover();
	await page.keyboard.press('3');
	await expect(area.locator('.mg [data-key]').first()).toBeVisible();
	// A month back each time, a year of them: each shows its events quickly.
	const started = Date.now();
	for (let i = 0; i < 12; i++) {
		const title = await page.locator('.ce-title').innerText();
		await page.keyboard.press('k');
		await expect(page.locator('.ce-title')).not.toHaveText(title);
		await expect(area.locator('.mg [data-key]').first()).toBeVisible();
	}
	const each = (Date.now() - started) / 12;
	console.log(`A month of three years' events shown in ${Math.round(each)} ms`);
	expect(each).toBeLessThan(1500);

	// Today's standup moved an hour asks which; This Event changes only today's.
	await page.keyboard.press('Home');
	await page.keyboard.press('1');
	const standup = area.locator('.tg-item').filter({ hasText: 'Daily standup' });
	const col = (await area.locator(`.tg-col[data-day="${TODAY}"]`).boundingBox())!;
	const box = (await standup.boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + 4);
	await page.mouse.down();
	await page.mouse.move(box.x + box.width / 2, box.y + 4 + col.height / 48, { steps: 3 });
	await page.mouse.move(box.x + box.width / 2, box.y + 4 + col.height / 24, { steps: 3 });
	await page.mouse.up();
	const ask = page.getByRole('alertdialog').or(page.getByRole('dialog', { name: 'Change a repeating event' }));
	await expect(ask).toBeVisible();
	await ask.getByRole('button', { name: 'Change' }).click();
	await expect.poll(async () => (await events(page, TODAY, TODAY)).find((e) => e.title === 'Daily standup')?.start).toBe(`${TODAY}T10:00`);
});

test('a reminder shows as a toast, and Open shows its event', async ({ page, request }) => {
	await openLayout(page);
	// An event a few seconds away, reminding as it starts.
	const at = new Date(Date.now() + 6000);
	const start = `${dayText(at)}T${pad(at.getHours())}:${pad(at.getMinutes())}:${pad(at.getSeconds())}`;
	const made = await request.post('/api/calendar-events', { data: { title: 'Dentist', start, reminders: [0] } });
	expect(made.ok()).toBe(true);
	const toast = page.getByText('“Dentist”: Today', { exact: false });
	await expect(toast).toBeVisible({ timeout: 20000 });
	await page.getByRole('button', { name: 'Open', exact: true }).click();
	// With no Event editor in the workspace, it opens in the pop-up (docs/editors/event.md).
	const popup = page.getByRole('dialog', { name: 'Event' });
	await expect(popup.getByRole('region', { name: 'Event', exact: true }).getByRole('heading')).toHaveText('Dentist');
	await expect(popup.getByRole('textbox', { name: 'Title' })).toHaveValue('Dentist');
});

test('a calendar event trigger is set in the Automations editor', async ({ page, request }) => {
	await request.post('/api/calendars', { data: { name: 'Work' } });
	const made = await (
		await request.post('/api/automations', { data: { name: 'Prepare', triggers: [{ kind: 'calendar_event', match: 'standup', offset: -15 }] } })
	).json();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Automations', exact: true }).click();
	await page.getByText('Prepare', { exact: true }).first().click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByText('15 minutes before “standup” events start').first()).toBeVisible();
	// Five minutes after it ends.
	await sidebar.getByRole('slider', { name: 'Minutes' }).focus();
	await page.keyboard.press('Enter');
	await sidebar.getByRole('textbox', { name: 'Minutes' }).fill('5');
	await page.keyboard.press('Enter');
	await expect
		.poll(async () => (await (await request.get(`/api/automations/${made.id}`)).json()).triggers[0].offset)
		.toBe(-5);
	await sidebar.getByRole('combobox', { name: 'When' }).click();
	await page.getByRole('option', { name: 'After it ends' }).click();
	await expect
		.poll(async () => (await (await request.get(`/api/automations/${made.id}`)).json()).triggers[0].text)
		.toBe('5 minutes after “standup” events end');
});

test("Go to a Day's calendar zooms out to months and years, by the pointer and by the keys (E93)", async ({ page }) => {
	const area = await openCalendar(page);
	const year = new Date().getFullYear();
	const go = page.getByRole('toolbar', { name: 'Calendar header' }).getByRole('button', { name: 'Go to a day' });
	await go.click();
	const picker = page.getByRole('dialog', { name: 'Date picker' });
	// Larger than a compact field's: away from its row, it's the regular month.
	expect((await picker.boundingBox())!.width).toBeGreaterThan(300);
	// Today is focused as it opens.
	await expect(picker.locator('.cm-day:focus')).toHaveAttribute('aria-pressed', 'true');

	// The title for the year's months, again for the decade's years; picking drills back in.
	await picker.getByRole('button', { name: /choose a month$/ }).click();
	await expect(picker.getByRole('button', { name: `January ${year}` })).toBeVisible();
	await picker.getByRole('button', { name: /choose a year$/ }).click();
	await expect(picker.getByRole('button', { name: String(year + 2), exact: true })).toBeVisible();
	await picker.getByRole('button', { name: String(year + 2), exact: true }).click();
	await picker.getByRole('button', { name: `March ${year + 2}` }).click();
	await expect(picker.getByRole('button', { name: /choose a month$/ })).toContainText(String(year + 2));
	await picker.getByRole('button', { name: `March 15, ${year + 2}` }).click();
	await expect(picker).toBeHidden();
	await expect(page.getByRole('toolbar', { name: 'Calendar header' }).locator('.ce-title')).toContainText(String(year + 2));

	// By the keys: the arrows move between months, Enter picks, Escape zooms back in before it closes.
	await go.click();
	await expect(picker.getByRole('button', { name: `March 15, ${year + 2}` })).toBeFocused();
	await picker.getByRole('button', { name: /choose a month$/ }).click();
	await expect(picker.getByRole('button', { name: `March ${year + 2}` })).toBeFocused();
	await page.keyboard.press('ArrowDown');
	await expect(picker.getByRole('button', { name: `July ${year + 2}` })).toBeFocused();
	await page.keyboard.press('Enter');
	await expect(picker.getByRole('button', { name: /choose a month$/ })).toContainText('July');
	await picker.getByRole('button', { name: /choose a month$/ }).click();
	await page.keyboard.press('Escape');
	await expect(picker.getByRole('button', { name: /choose a month$/ })).toContainText('July');
	await page.keyboard.press('Escape');
	await expect(picker).toBeHidden();
});

test('undoing a calendar’s deletion brings its events back with their links', async ({ page, request }) => {
	const made = await (await request.post('/api/calendars', { data: { name: 'Home' } })).json();
	const links = [{ kind: 'url', target: 'https://example.com/', label: 'Site' }];
	await request.post('/api/calendar-events', { data: { calendar: made.id, title: 'Dentist', start: `${TODAY}T09:00`, links } });
	const area = await openCalendar(page);
	// The calendars' list, shown by the header's toggle when it's closed.
	const row = page.locator(`[data-calendar="${made.id}"]`);
	if (!(await row.isVisible())) await page.getByRole('button', { name: 'Calendars', exact: true }).click();
	await row.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
	const ask = page.getByRole('dialog');
	if (await ask.isVisible().catch(() => false)) await ask.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(row).toHaveCount(0);
	expect(await events(page, TODAY, TODAY)).toEqual([]);

	await area.hover({ position: { x: 8, y: 8 } });
	await page.keyboard.press('Control+z');
	await expect(row).toBeVisible();
	await expect.poll(async () => (await events(page, TODAY, TODAY)).map((e) => e.title)).toEqual(['Dentist']);
	const [back] = (await events(page, TODAY, TODAY)) as unknown as { links: unknown[] }[];
	expect(back.links).toEqual(links);
});

test('an undo the engine refuses says so and can be undone again', async ({ page, request }) => {
	const made = await (await request.post('/api/calendars', { data: { name: 'Home' } })).json();
	const area = await openCalendar(page);
	const row = page.locator(`[data-calendar="${made.id}"]`);
	if (!(await row.isVisible())) await page.getByRole('button', { name: 'Calendars', exact: true }).click();
	await row.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
	const ask = page.getByRole('dialog');
	if (await ask.isVisible().catch(() => false)) await ask.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(row).toHaveCount(0);

	await page.route('**/api/calendars', (route) =>
		route.request().method() === 'POST' ? route.fulfill({ status: 422, json: { detail: 'Refused for the test' } }) : route.continue()
	);
	await area.hover({ position: { x: 8, y: 8 } });
	await page.keyboard.press('Control+z');
	await expect(page.getByText(/Couldn't undo .Delete Calendar.: Refused for the test/).first()).toBeVisible();
	await expect(row).toHaveCount(0);

	// Still the step to undo.
	await page.unroute('**/api/calendars');
	await area.hover({ position: { x: 8, y: 8 } });
	await page.keyboard.press('Control+z');
	await expect(row).toBeVisible();
});

test('a slow deletion shows the calendar going, and a slow undo says so in the status bar', async ({ page, request }) => {
	const made = await (await request.post('/api/calendars', { data: { name: 'Slow' } })).json();
	const area = await openCalendar(page);
	const row = page.locator(`[data-calendar="${made.id}"]`);
	if (!(await row.isVisible())) await page.getByRole('button', { name: 'Calendars', exact: true }).click();
	// Each answer held a second and a half, as a big calendar's takes seconds.
	const slowly = async (route: import('@playwright/test').Route) => {
		await new Promise((r) => setTimeout(r, 1500));
		await route.continue();
	};
	await page.route(`**/api/calendars/${made.id}`, (route) => (route.request().method() === 'DELETE' ? slowly(route) : route.continue()));
	await row.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
	const ask = page.getByRole('dialog');
	if (await ask.isVisible().catch(() => false)) await ask.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(row).toHaveAttribute('aria-busy', 'true');
	await expect(row).toHaveCount(0);

	await page.route('**/api/calendars', (route) => (route.request().method() === 'POST' ? slowly(route) : route.continue()));
	await area.hover({ position: { x: 8, y: 8 } });
	await page.keyboard.press('Control+z');
	const undoing = page.locator('.sb-text', { hasText: 'Undoing Delete Calendar…' });
	await expect(undoing).toBeVisible();
	await expect(row).toBeVisible();
	await expect(undoing).toHaveCount(0);
});

test('a calendar is deleted by keyboard alone: its row is reached by Tab, its menu by the context-menu key (H202)', async ({ page, request }) => {
	const made = await (await request.post('/api/calendars', { data: { name: 'Keys' } })).json();
	const next = await (await request.post('/api/calendars', { data: { name: 'Next' } })).json();
	await openCalendar(page);
	const row = page.locator(`[data-calendar="${made.id}"]`);
	if (!(await row.isVisible())) await page.getByRole('button', { name: 'Calendars', exact: true }).click();
	// The sections and rows are one Tab stop: Shift+Tab from New Calendar comes onto the first.
	await page.getByRole('button', { name: 'New Calendar', exact: true }).focus();
	await page.keyboard.press('Shift+Tab');
	await expect(page.getByRole('button', { name: 'My Calendars' })).toBeFocused();
	for (let i = 0; i < 10 && !(await row.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('ArrowDown');
	await expect(row).toBeFocused();
	// Space hides it and shows it again, as its box does.
	await page.keyboard.press(' ');
	await expect(row).toHaveAttribute('aria-pressed', 'false');
	await page.keyboard.press(' ');
	await expect(row).toHaveAttribute('aria-pressed', 'true');
	// A click anywhere on the row does too, its box once.
	await row.getByText('Keys', { exact: true }).click();
	await expect(row).toHaveAttribute('aria-pressed', 'false');
	await row.locator('.cp-box label, .cp-box input').first().click();
	await expect(row).toHaveAttribute('aria-pressed', 'true');
	await row.focus();
	await page.keyboard.press('Shift+F10');
	const menu = page.getByRole('menu', { name: 'Keys' });
	await expect(menu).toBeVisible();
	// Delete is the last item.
	await page.keyboard.press('End');
	await page.keyboard.press('Enter');
	const ask = page.getByRole('dialog');
	if (await ask.isVisible().catch(() => false)) {
		await ask.getByRole('button', { name: 'Delete', exact: true }).focus();
		await page.keyboard.press('Enter');
	}
	await expect(row).toHaveCount(0);
	expect(((await (await request.get('/api/calendars')).json()).calendars as { id: string }[]).some((c) => c.id === made.id)).toBe(false);
	// Focus goes to the row now in its place.
	await expect(page.locator(`[data-calendar="${next.id}"]`)).toBeFocused();
});

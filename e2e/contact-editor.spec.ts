/* The Contact editor (docs/editors/contact.md): one contact, shown from the Contacts editor: who
   they are, their details in words, notes edited as Markdown and undone, the pin, Write Email,
   opening it in the pop-up when no Contact editor shows it, and its Activity: mail and events
   with them, each opening in its editor (a message from long ago listed down to it), and an
   attendee or a sender opening their contact. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';
import { account, mailServer } from './mail-server.ts';

async function openContacts(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Contacts', exact: true }).click();
	const area = page.getByRole('region', { name: 'Contacts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

test('a contact chosen in Contacts shows in a Contact editor, which can keep its own', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const year = new Date().getFullYear() - 30;
	const ana = await (await request.post('/api/contacts', {
		data: {
			address_book: book.id, given: 'Ana', family: 'Lima', organization: 'Lima Foods', title: 'Chef', groups: ['Family'],
			emails: ['ana@lima.br'], phones: ['+1 555 0100'], websites: ['lima.example'], birthday: `${year}-12-31`, notes: 'Likes **figs**'
		}
	})).json();
	const bo = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Bo' } })).json();

	const area = await openContacts(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Contact', exact: true }).click();
	const ce = page.getByRole('region', { name: 'Contact', exact: true });
	await expect(ce.getByText('No contact chosen.')).toBeVisible();

	// Chosen in Contacts, they show: who they are, their details, and their notes as Markdown.
	await area.locator(`[data-contact="${ana.id}"]`).click();
	await expect(ce.getByRole('heading')).toHaveText('Ana Lima');
	await expect(ce.getByText('Chef · Lima Foods')).toBeVisible();
	await expect(ce.getByText('Family')).toBeVisible();
	await expect(ce.getByRole('link', { name: '+1 555 0100' })).toHaveAttribute('href', 'tel:+15550100');
	// The rest of a phone number's row, its label, edits it in the sidebar.
	await ce.locator('.cd-row').filter({ hasText: '+1 555 0100' }).locator('.cd-hint').click();
	await expect(page.locator('[data-area]').filter({ has: ce }).getByRole('complementary', { name: 'Sidebar' }).getByRole('textbox', { name: 'Phone number' })).toBeFocused();
	await expect(ce.getByRole('link', { name: 'lima.example' })).toHaveAttribute('href', 'https://lima.example');
	const turns = new Date().getMonth() === 11 && new Date().getDate() === 31 ? 'Turns 30 today' : 'Turns 30 in';
	await expect(ce.getByText(turns)).toBeVisible();
	await expect(ce.locator('.cn-text strong')).toHaveText('figs');

	// The notes edited here are saved, and undone as one step.
	await ce.getByRole('button', { name: 'Edit', exact: true }).click();
	await ce.getByRole('textbox', { name: 'Notes' }).fill('- Figs\n- Tea');
	await ce.getByRole('textbox', { name: 'Notes' }).press('Control+Enter');
	await expect(ce.locator('.cn-text li')).toHaveCount(2);
	await ce.hover();
	await page.keyboard.press('Control+z');
	await expect(ce.locator('.cn-text strong')).toHaveText('figs');

	// The sidebar is the fields without the notes; a change there shows on the page.
	const sidebar = page.locator('.ce').getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByRole('textbox', { name: 'Notes' })).toHaveCount(0);
	const title = sidebar.getByRole('textbox', { name: 'Job Title' });
	await title.fill('Head Chef');
	await title.press('Enter');
	await expect(ce.getByText('Head Chef · Lima Foods')).toBeVisible();

	// Kept here, it stays when another is chosen.
	await page.getByRole('button', { name: 'Keep this contact here' }).click();
	await area.locator(`[data-contact="${bo.id}"]`).click();
	await expect(ce.getByRole('heading')).toHaveText('Ana Lima');
	await page.getByRole('button', { name: 'Keep this contact here' }).click();
	await expect(ce.getByRole('heading')).toHaveText('Bo');
});

test('double-clicking a contact with no Contact editor opens one in a pop-up; Write Email writes to them', async ({ page, request }) => {
	// Write Email needs an account with mail (QA-106), there before the page reads them.
	const server = await mailServer(0);
	try {
		await account(request, server.url);
		await popUp(page, request);
	} finally {
		server.stop();
	}
});

async function popUp(page: Page, request: APIRequestContext) {
	const book = await (await request.post('/api/address-books', { data: { name: 'Work' } })).json();
	const sam = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Sam Lee', emails: ['sam@lee.ca'] } })).json();
	const area = await openContacts(page);
	await area.locator(`[data-contact="${sam.id}"]`).dblclick();
	const popup = page.getByRole('dialog', { name: 'Contact' });
	const ce = popup.getByRole('region', { name: 'Contact', exact: true });
	await expect(ce.getByRole('heading')).toHaveText('Sam Lee');
	// The Contacts area is still there.
	await expect(page.getByRole('toolbar', { name: 'Contacts header' })).toBeVisible();

	// Write Email starts a new message to them in a Mail editor.
	await ce.getByRole('button', { name: 'Write Email' }).click();
	await expect(page.getByRole('textbox', { name: 'To' })).toHaveValue('Sam Lee <sam@lee.ca>');
}

/** An invitation from the organizer to `people`, `days` from now at noon UTC, or all that day
    with `allDay`, as iCalendar. */
function invitation(title: string, days: number, people: string[], allDay = false): string {
	const at = new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10).replaceAll('-', '');
	const when = allDay ? [`DTSTART;VALUE=DATE:${at}`] : [`DTSTART:${at}T120000Z`, 'DURATION:PT1H'];
	return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Test//EN', 'BEGIN:VEVENT', `UID:${title}`, `SUMMARY:${title}`, ...when,
		...people.map((p) => `ATTENDEE;PARTSTAT=ACCEPTED:mailto:${p}`), 'END:VEVENT', 'END:VCALENDAR', ''].join('\r\n');
}

test('Activity shows the mail and events with them, each opening; an attendee or sender opens their contact', async ({ page, request }) => {
	const server = await mailServer(4); // From Ana: Plans for Friday and Message 3; from Bo: Message 2.
	try {
		await account(request, server.url);
		const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
		const ana = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Ana Lima', emails: ['ana@example.com'] } })).json();
		await request.post('/api/contacts', { data: { address_book: book.id, name: 'Sam Lee', emails: ['sam@lee.ca'] } });
		const cal = await (await request.post('/api/calendars', { data: { name: 'Work' } })).json();
		// All-day ones too, which have no time, placed by their days.
		for (const [title, days, allDay] of [['Lunch', 2, false], ['Offsite', 4, true], ['Kickoff', -7, false], ['Retreat', -10, true]] as const) {
			const made = await request.post('/api/calendar-events', { data: { calendar: cal.id, ics: invitation(title, days, ['Ana@Example.com', 'sam@lee.ca'], allDay) } });
			expect(made.ok(), await made.text()).toBe(true);
		}

		const area = await openContacts(page);
		await page.getByRole('button', { name: 'Editor type: Info' }).click();
		await page.getByRole('menuitem', { name: 'Contact', exact: true }).click();
		const ce = page.getByRole('region', { name: 'Contact', exact: true });
		await area.locator(`[data-contact="${ana.id}"]`).click();
		await expect(ce.getByRole('heading')).toHaveText('Ana Lima');

		// Her mail, and not Bo's; her events, coming then past.
		await expect(ce.getByRole('button', { name: 'Plans for Friday' })).toBeVisible();
		await expect(ce.getByRole('button', { name: 'Message 3' })).toBeVisible();
		await expect(ce.getByRole('button', { name: 'Message 2' })).toHaveCount(0);
		await expect(ce.getByText('Coming')).toBeVisible();
		await expect(ce.getByRole('button', { name: /Lunch/ })).toBeVisible();
		await expect(ce.getByRole('button', { name: /Kickoff/ })).toBeVisible();
		const rows = ce.getByRole('button', { name: /^(Lunch|Offsite|Kickoff|Retreat)/ });
		await expect(rows).toHaveCount(4);
		const shown = await rows.allInnerTexts();
		expect(shown.map((r) => r.split(/\s/)[0])).toEqual(['Lunch', 'Offsite', 'Kickoff', 'Retreat']);
		expect(shown.join(' ')).not.toContain('1970');

		// An event opens in an Event editor, where an attendee who's a contact opens theirs.
		await ce.getByRole('button', { name: /Lunch/ }).click();
		const ev = page.getByRole('dialog', { name: 'Event' }).getByRole('region', { name: 'Event', exact: true });
		await expect(ev.getByRole('heading')).toHaveText('Lunch');
		await expect(ev.getByText('Ana Lima')).toBeVisible();
		await ev.getByRole('button', { name: 'Open in Contact Editor' }).nth(1).click();
		await expect(ce.getByRole('heading')).toHaveText('Sam Lee');
		await page.keyboard.press('Escape');

		// A message opens in a Mail editor, swapped in for the Contact editor, where its sender
		// opens her contact, in the pop-up since none shows it now.
		await area.locator(`[data-contact="${ana.id}"]`).click();
		await ce.getByRole('button', { name: 'Plans for Friday' }).click();
		const message = page.getByRole('region', { name: 'Message', exact: true });
		await expect(message.getByText('Plans for Friday', { exact: true })).toBeVisible();
		await expect(ce).toHaveCount(0);
		await page.getByRole('button', { name: 'Open in Contact Editor' }).click();
		await expect(page.getByRole('dialog', { name: 'Contact' }).getByRole('region', { name: 'Contact', exact: true }).getByRole('heading')).toHaveText('Ana Lima');
	} finally {
		server.stop();
	}
});

test('a message from long ago opens in its folder listed down to it', async ({ page, request }) => {
	const server = await mailServer(300, true); // Ana sent only the oldest, past the first page.
	try {
		await account(request, server.url);
		const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
		const ana = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Ana Lima', emails: ['ana@example.com'] } })).json();
		const area = await openContacts(page);
		await page.getByRole('button', { name: 'Editor type: Info' }).click();
		await page.getByRole('menuitem', { name: 'Contact', exact: true }).click();
		const ce = page.getByRole('region', { name: 'Contact', exact: true });
		await area.locator(`[data-contact="${ana.id}"]`).click();
		await ce.getByRole('button', { name: 'Plans for Friday' }).click();
		const row = page.getByRole('listbox', { name: 'Messages' }).getByRole('option', { name: /Plans for Friday/ });
		await expect(row).toBeVisible();
		await expect(row).toHaveAttribute('aria-selected', 'true');
	} finally {
		server.stop();
	}
});

test('a field clicked on the page, or given Enter, is focused in the sidebar (E103)', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const ana = await (await request.post('/api/contacts', {
		data: { address_book: book.id, given: 'Ana', family: 'Lima', organization: 'Lima Foods', title: 'Chef', emails: ['ana@lima.br'], birthday: '1990-12-31' }
	})).json();
	const area = await openContacts(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Contact', exact: true }).click();
	const ce = page.getByRole('region', { name: 'Contact', exact: true });
	await area.locator(`[data-contact="${ana.id}"]`).click();
	await expect(ce.getByRole('heading')).toHaveText('Ana Lima');
	const sidebar = page.locator('[data-area]').filter({ has: ce }).getByRole('complementary', { name: 'Sidebar' });

	// Closed, a click on what they do opens it and puts the caret in Organization.
	await ce.hover();
	await page.keyboard.press('n');
	await expect(sidebar).toBeHidden();
	await ce.getByRole('button', { name: 'Chef · Lima Foods' }).click();
	await expect(sidebar.getByRole('textbox', { name: 'Organization' })).toBeFocused();

	// By keyboard: the birthday focused and Enter goes to Birthday.
	await ce.locator('.cd-row').filter({ hasText: '1990' }).focus();
	await page.keyboard.press('Enter');
	await expect(sidebar.getByRole('textbox', { name: 'Birthday' })).toBeFocused();

	// An email address's text is a button that writes to them; the rest of its row, its label,
	// edits it in the sidebar, by click or by keyboard (Enter on the row).
	await expect(ce.getByRole('button', { name: 'ana@lima.br', exact: true })).toBeVisible();
	const email = ce.locator('.cd-row').filter({ hasText: 'ana@lima.br' });
	await email.locator('.cd-hint').click();
	await expect(sidebar.getByRole('textbox', { name: 'Email address' })).toBeFocused();
	await email.focus();
	await page.keyboard.press('Enter');
	await expect(sidebar.getByRole('textbox', { name: 'Email address' })).toBeFocused();
});

/* The Contacts editor (docs/editors/contacts.md): contacts listed by address book and group,
   changed in the sidebar and undone, dragged onto a group, searched, and thousands drawn only
   where they're in view. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

async function openContacts(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Contacts', exact: true }).click();
	const area = page.getByRole('region', { name: 'Contacts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

const contact = async (page: Page, id: string) => (await (await page.request.get(`/api/contacts/${id}`)).json()) as { title: string; groups: string[] };

test('contacts are changed in the sidebar, undone, grouped by dragging and searched', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const ana = await (await request.post('/api/contacts', { data: { address_book: book.id, given: 'Ana', family: 'Lima', groups: ['Family'], emails: ['ana@lima.br'] } })).json();
	const bo = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Bo', phones: ['555-0100'] } })).json();
	const area = await openContacts(page);
	const panel = page.getByRole('complementary', { name: 'Address Books' });

	await expect(area.locator('[data-contact]')).toHaveCount(2);
	await expect(area.getByText('ana@lima.br')).toBeVisible();
	await expect(panel.getByText('Friends')).toBeVisible();

	// Changed in the sidebar, then undone.
	await area.locator(`[data-contact="${ana.id}"]`).click();
	const title = page.getByRole('textbox', { name: 'Job Title' });
	await title.fill('Chef');
	await title.press('Enter');
	await expect.poll(async () => (await contact(page, ana.id)).title).toBe('Chef');
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await contact(page, ana.id)).title).toBe('');

	// Dragged onto a group, Bo joins it; the group shows both.
	const family = panel.getByRole('button', { name: /Family/ });
	await area.locator(`[data-contact="${bo.id}"]`).dragTo(family);
	await expect.poll(async () => (await contact(page, bo.id)).groups).toEqual(['Family']);
	await family.click();
	await expect(area.locator('[data-contact]')).toHaveCount(2);

	// Searched, closest first.
	await panel.getByRole('button', { name: /All Contacts/ }).click();
	await page.getByRole('searchbox', { name: 'Search contacts' }).fill('555');
	await expect(area.locator('[data-contact]')).toHaveCount(1);
	await expect(area.locator(`[data-contact="${bo.id}"]`)).toBeVisible();
});

test('thousands of contacts are listed, drawing and asking for only those in view', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Many' } })).json();
	const cards = Array.from({ length: 2000 }, (_, i) => `BEGIN:VCARD\r\nVERSION:3.0\r\nUID:p${i}\r\nFN:Person ${String(i).padStart(4, '0')}\r\nEMAIL:p${i}@x.ca\r\nEND:VCARD\r\n`).join('');
	await request.post(`/api/address-books/${book.id}/import`, { data: { text: cards } });
	const area = await openContacts(page);

	const started = Date.now();
	await expect(area.getByText('Person 0000', { exact: true })).toBeVisible();
	expect(Date.now() - started).toBeLessThan(3000);
	const drawn = await area.locator('[data-contact]').count();
	expect(drawn).toBeGreaterThan(5);
	expect(drawn).toBeLessThan(200);
	// Only what's in view is asked for: scrolled to the end, the last contacts come, with their
	// email addresses (H194).
	await area.locator('.cr').evaluate((el) => (el.scrollTop = el.scrollHeight));
	await expect(area.getByText('p1999@x.ca', { exact: true })).toBeVisible();
	// A search lists every match, closest first.
	await page.getByRole('searchbox', { name: 'Search contacts' }).fill('person 1999');
	await expect(area.locator('[data-contact]')).toHaveCount(1);
	await expect(area.getByText('p1999@x.ca', { exact: true })).toBeVisible();
});

test('contacts are grouped by letter, organization or address book, and shown as cards (33e2)', async ({ page, request }) => {
	const friends = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const work = await (await request.post('/api/address-books', { data: { name: 'Work' } })).json();
	await request.post('/api/contacts', { data: { address_book: friends.id, name: 'Ana Lima', organization: 'Acme', title: 'Chef', emails: ['ana@lima.br'], phones: ['555-0100'] } });
	await request.post('/api/contacts', { data: { address_book: work.id, name: 'Bo Chen', organization: 'Acme' } });
	await request.post('/api/contacts', { data: { address_book: work.id, name: 'Émile Roy' } });
	const area = await openContacts(page);
	const header = page.getByRole('toolbar', { name: 'Contacts header' });
	const headings = () => area.locator('[data-section]').allInnerTexts();
	const groupBy = async (name: string) => {
		await header.getByRole('button', { name: 'View', exact: true }).click();
		await page.getByRole('menuitem', { name: 'Group By' }).hover();
		await page.getByRole('menuitem', { name, exact: true }).click();
	};

	// By first letter, its accent aside, as a new area has it.
	await expect.poll(headings).toEqual(['A\n1', 'B\n1', 'E\n1']);
	await groupBy('Organization');
	await expect.poll(headings).toEqual(['Acme\n2', 'No Organization\n1']);
	// Closed, a section's contacts aren't drawn.
	await area.locator('[data-section="organization:acme"]').click();
	await expect(area.locator('[data-contact]')).toHaveCount(1);
	await groupBy('Address Book');
	await expect.poll(headings).toEqual(['Friends\n1', 'Work\n2']);
	// Showing one address book, there's nothing to group by.
	await page.getByRole('complementary', { name: 'Address Books' }).getByRole('button', { name: /Work/ }).click();
	await expect.poll(headings).toEqual([]);
	await expect(area.locator('[data-contact]')).toHaveCount(2);

	// As cards: the picture, name, title and organization, email and phone, and Open.
	await page.getByRole('complementary', { name: 'Address Books' }).getByRole('button', { name: /All Contacts/ }).click();
	await header.locator('label[data-tooltip="Cards"]').click();
	const ana = area.locator('.cc-card', { hasText: 'Ana Lima' });
	await expect(ana).toContainText('Chef · Acme');
	await expect(ana).toContainText('ana@lima.br');
	await expect(ana).toContainText('555-0100');
	// Card Backgrounds, on by default: a card has a surface of its own; off, it's transparent.
	const background = () => ana.evaluate((el) => getComputedStyle(el).backgroundColor);
	expect(await background()).not.toBe('rgba(0, 0, 0, 0)');
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Card Backgrounds' }).click();
	await expect.poll(background).toBe('rgba(0, 0, 0, 0)');
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Card Backgrounds' }).click();
	await expect.poll(background).not.toBe('rgba(0, 0, 0, 0)');
	await ana.getByRole('button', { name: 'Open' }).click();
	await expect(page.getByRole('dialog', { name: 'Contact' }).getByRole('heading', { name: 'Ana Lima' })).toBeVisible();
});

test('thousands of contacts as cards draw only the rows in view', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Many' } })).json();
	const cards = Array.from({ length: 3000 }, (_, i) => `BEGIN:VCARD\r\nVERSION:3.0\r\nUID:p${i}\r\nFN:${String.fromCharCode(65 + (i % 26))}erson ${i}\r\nORG:Org ${i % 40}\r\nEMAIL:p${i}@x.ca\r\nEND:VCARD\r\n`).join('');
	await request.post(`/api/address-books/${book.id}/import`, { data: { text: cards } });
	const area = await openContacts(page);
	await expect(area.locator('[data-section]').first()).toBeVisible();
	await page.getByRole('toolbar', { name: 'Contacts header' }).locator('label[data-tooltip="Cards"]').click();

	const started = Date.now();
	await expect(area.locator('.cc-card').first()).toBeVisible();
	expect(Date.now() - started).toBeLessThan(3000);
	const drawn = await area.locator('.cc-card').count();
	expect(drawn).toBeGreaterThan(5);
	expect(drawn).toBeLessThan(300);
	await area.locator('.cr').evaluate((el) => el.scrollTo(0, el.scrollHeight / 2));
	await expect.poll(() => area.locator('.cc-card').count()).toBeLessThan(300);
});

test("Ctrl+Z in Groups with nothing typed undoes the group added, never the field's own text (QA-99)", async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const ana = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Ana' } })).json();
	const area = await openContacts(page);
	await area.locator(`[data-contact="${ana.id}"]`).click();
	const groups = page.getByRole('textbox', { name: 'Groups' });
	await groups.fill('Family');
	await groups.press('Enter');
	await expect.poll(async () => (await contact(page, ana.id)).groups).toEqual(['Family']);
	// The field keeps the focus: Ctrl+Z there is the window's undo of the change.
	await groups.press('Control+z');
	await expect.poll(async () => (await contact(page, ana.id)).groups).toEqual([]);
	await expect(groups).toHaveValue('');
	await groups.blur();
	await page.waitForTimeout(500);
	expect((await contact(page, ana.id)).groups).toEqual([]);
});

test('contacts still being asked for when a search changes are asked for again', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	for (const name of ['Ana', 'Bo']) await request.post('/api/contacts', { data: { address_book: book.id, name: `${name} Person`, emails: [`${name.toLowerCase()}@x.ca`] } });
	const area = await openContacts(page);
	await expect(area.getByText('ana@x.ca')).toBeVisible();

	// The first search's contacts are held until the second search's order has come.
	let release = () => {};
	const held = new Promise<void>((resolve) => (release = resolve));
	let first = true;
	await page.route('**/api/contacts-by-id?*', async (route) => {
		if (!first) return route.continue();
		first = false;
		await held;
		await route.continue();
	});
	const search = page.getByRole('searchbox', { name: 'Search contacts' });
	const asked = page.waitForRequest(/\/api\/contacts-by-id/);
	await search.fill('person');
	await asked;
	const ordered = page.waitForResponse(/\/api\/contact-order.*search=perso(&|$)/);
	await search.fill('perso');
	await ordered;
	await expect(area.locator('[data-contact]')).toHaveCount(2);
	await expect(area.getByText('ana@x.ca')).toBeHidden();
	release();
	await expect(area.getByText('ana@x.ca')).toBeVisible();
	await expect(area.getByText('bo@x.ca')).toBeVisible();
});

const vcards = (n: number) => Array.from({ length: n }, (_, i) => `BEGIN:VCARD\r\nVERSION:3.0\r\nUID:p${i}\r\nFN:Person ${String(i).padStart(4, '0')}\r\nEMAIL:p${i}@x.ca\r\nEND:VCARD\r\n`).join('');

const howMany = async (page: Page, book: string) => ((await (await page.request.get(`/api/contacts?address_books=${book}`)).json()) as { contacts: unknown[] }).contacts.length;

test('more contacts than a request takes are moved and deleted in batches, each one undo step (QA-2)', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Many' } })).json();
	const other = await (await request.post('/api/address-books', { data: { name: 'Other' } })).json();
	await request.post(`/api/address-books/${book.id}/import`, { data: { text: vcards(1200) } });
	const area = await openContacts(page);
	await expect(area.getByText('Person 0000', { exact: true })).toBeVisible();
	const sent: string[] = [];
	page.on('request', (r) => {
		if (r.method() !== 'GET' && r.url().includes('/api/contacts')) sent.push(`${r.method()} ${new URL(r.url()).pathname}`);
	});
	const step = async (keys: string, book_id: string, count: number) => {
		await area.hover();
		await page.keyboard.press(keys);
		await expect.poll(() => howMany(page, book_id)).toBe(count);
	};

	await area.locator('[data-contact]').first().click();
	await area.hover();
	await page.keyboard.press('a');
	await page.keyboard.press('x');
	await expect.poll(() => howMany(page, book.id)).toBe(0);
	expect(sent).toEqual(Array(3).fill('POST /api/contacts/delete'));
	await step('Control+z', book.id, 1200);
	await step('Control+Shift+z', book.id, 0);
	await step('Control+z', book.id, 1200);

	// Moved by dragging what's selected onto the other address book.
	await expect(area.getByText('Person 0000', { exact: true })).toBeVisible();
	await area.locator('[data-contact]').first().click();
	await area.hover();
	await page.keyboard.press('a');
	await area.locator('[data-contact]').first().dragTo(page.getByRole('complementary', { name: 'Address Books' }).getByRole('button', { name: /Other/ }));
	await expect.poll(() => howMany(page, other.id)).toBe(1200);
	await step('Control+z', other.id, 0);
	expect(await howMany(page, book.id)).toBe(1200);
});

test('a delete that fails says so, contacts and address books alike (QA-1, QA-2)', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const ana = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Ana' } })).json();
	const area = await openContacts(page);
	const refused = { status: 400, contentType: 'application/json', body: JSON.stringify({ detail: 'the database closed' }) };
	await page.route('**/api/contacts/delete', (route) => route.fulfill(refused));
	await page.route(`**/api/address-books/${book.id}`, (route) => (route.request().method() === 'DELETE' ? route.fulfill(refused) : route.continue()));

	await area.locator(`[data-contact="${ana.id}"]`).click();
	await area.hover();
	await page.keyboard.press('x');
	await expect(page.getByText('1 contact wasn’t deleted: the database closed').first()).toBeVisible();

	await page.getByRole('complementary', { name: 'Address Books' }).getByRole('button', { name: /Friends/ }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
	await expect(page.getByText('the database closed', { exact: true }).first()).toBeVisible();
});

test('the list stays where it was scrolled when a contact changes elsewhere (QA-4)', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Many' } })).json();
	await request.post(`/api/address-books/${book.id}/import`, { data: { text: vcards(600) } });
	const area = await openContacts(page);
	await area.getByText('Person 0001', { exact: true }).click();
	const list = area.locator('.cr');
	await list.evaluate((el) => (el.scrollTop = el.scrollHeight / 2));
	await expect(area.getByText('Person 0300', { exact: true })).toBeVisible();
	const at = await list.evaluate((el) => el.scrollTop);
	await request.patch('/api/contacts/p300', { data: { organization: 'Elsewhere' } });
	await expect(area.getByText('Elsewhere', { exact: true })).toBeVisible();
	await page.waitForTimeout(300);
	expect(await list.evaluate((el) => el.scrollTop)).toBe(at);
	// Chosen with the keys, the one shown is still brought into view.
	await area.hover();
	await page.keyboard.press('j');
	await expect(area.getByText('Person 0002', { exact: true })).toBeInViewport();
});

test('right to left, phone numbers and email addresses still read left to right (QA-10)', async ({ page, request }) => {
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const bo = await (await request.post('/api/contacts', { data: { address_book: book.id, name: 'Bo', phones: ['+1 416 555 0000'], emails: ['bo@x.ca'] } })).json();
	const area = await openContacts(page);
	await page.evaluate(() => (document.documentElement.dir = 'rtl'));
	// Its first character left of its last, in the list and in the sidebar's field.
	const reads = (el: Element) => {
		const node = el.firstChild!;
		const at = (i: number) => {
			const range = document.createRange();
			range.setStart(node, i);
			range.setEnd(node, i + 1);
			return range.getBoundingClientRect().left;
		};
		return at(0) < at(node.textContent!.length - 1);
	};
	for (const value of ['+1 416 555 0000', 'bo@x.ca']) expect(await area.getByText(value).evaluate(reads)).toBe(true);
	await area.locator(`[data-contact="${bo.id}"]`).click();
	const field = page.getByRole('textbox', { name: 'Phone number', exact: true });
	await expect(field).toHaveValue('+1 416 555 0000');
	await expect(field).toHaveAttribute('dir', 'ltr');
});

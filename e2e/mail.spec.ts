/* The Mail editor (docs/editors/mail.md): an account's folders and a long Inbox drawn only where
   it's in view and paged as it scrolls; a message in HTML in its frame, its pictures from the web
   waiting for Show Pictures; a plain one marked read once shown; flagging undone, a drag onto a
   folder and a delete to the Trash; a reply written, saved to Drafts as it's typed and sent, and
   a new message to a contact suggested. The account's servers are `engine/tests/serve_mail.py`,
   the engine tests' IMAP and SMTP servers, started for each test. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test, undoable } from './fixtures.ts';
import { account, mailServer } from './mail-server.ts';

type Message = { id: string; subject: string; folder: string; read: boolean; flagged: boolean };

const find = async (request: APIRequestContext, params: Record<string, string>) =>
	((await (await request.get(`/api/mail?${new URLSearchParams({ limit: '0', ...params })}`)).json()).messages as Message[]);
const bySubject = async (request: APIRequestContext, subject: string) => (await find(request, { subject })).find((m) => m.subject === subject)!;

async function openMail(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Mail', exact: true }).click();
	const list = page.getByRole('region', { name: 'Messages', exact: true });
	await expect(list).toBeVisible();
	return list;
}

test('an Inbox of thousands is drawn where it is in view, and paged as it scrolls', async ({ page, request }) => {
	const server = await mailServer(1500);
	try {
		await account(request, server.url);
		const list = await openMail(page);
		await expect(page.getByRole('complementary', { name: 'Folders' }).getByText('Work')).toBeVisible();
		await expect(list.getByText("This week's sale")).toBeVisible();
		const drawn = await list.locator('[data-message]').count();
		expect(drawn).toBeGreaterThan(5);
		expect(drawn).toBeLessThan(200);
		// Scrolled to the end again and again, the oldest comes.
		await expect(async () => {
			await list.locator('[role="listbox"]').evaluate((el) => el.scrollTo(0, el.scrollHeight));
			await expect(list.getByText('Plans for Friday', { exact: true })).toBeVisible({ timeout: 500 });
		}).toPass({ timeout: 20_000 });
	} finally {
		server.stop();
	}
});

test('messages are read, flagged and undone, dragged onto a folder and deleted', async ({ page, request }) => {
	const server = await mailServer(30);
	try {
		await account(request, server.url);
		// The picture from the web, shown once asked for, comes from here rather than the internet.
		const pixel = Buffer.from('R0lGODlhAQABAAAAACw=', 'base64');
		let fetched = 0;
		await page.route('https://pictures.shop.example/**', (route) => {
			fetched++;
			return route.fulfill({ body: pixel, contentType: 'image/gif' });
		});
		const list = await openMail(page);
		const sale = await bySubject(request, "This week's sale");

		// HTML in its frame, its own picture in it and the web's waiting for Show Pictures.
		await list.locator(`[data-message="${sale.id}"]`).click();
		const frame = page.locator('iframe.mm-frame');
		// The engine's page, fetched with the session's key, its policy in it.
		await expect(frame).toHaveAttribute('srcdoc', /Content-Security-Policy" content="default-src 'none'; img-src data:;/);
		await expect(frame).toHaveAttribute('sandbox', 'allow-popups allow-popups-to-escape-sandbox');
		await expect(page.frameLocator('iframe.mm-frame').getByRole('heading', { name: 'Half off' })).toBeVisible();
		expect(fetched).toBe(0);
		await page.getByRole('button', { name: 'Show Pictures' }).click();
		await expect(frame).toHaveAttribute('srcdoc', /img-src data: https: http:;/);
		await expect.poll(() => fetched).toBeGreaterThan(0);
		await expect.poll(async () => (await bySubject(request, "This week's sale")).read).toBe(true);

		// A plain one: its text, a link in it; flagged with S, and undone.
		const plain = await bySubject(request, 'Message 29');
		await list.locator(`[data-message="${plain.id}"]`).click();
		await expect(page.getByRole('link', { name: 'https://example.com/29' })).toBeVisible();
		await list.hover();
		await page.keyboard.press('s');
		await expect.poll(async () => (await bySubject(request, 'Message 29')).flagged).toBe(true);
		// The step is pushed once the engine's answer arrives, a moment after the change is made.
		await undoable(page, 'Flag');
		await list.hover();
		await page.keyboard.press('Control+z');
		await expect.poll(async () => (await bySubject(request, 'Message 29')).flagged).toBe(false);

		// Dragged onto Archive it moves there, and undoing brings it back.
		const archive = page.getByRole('complementary', { name: 'Folders' }).getByRole('button', { name: /Archive/ });
		await list.locator(`[data-message="${plain.id}"]`).dragTo(archive);
		await expect.poll(async () => (await bySubject(request, 'Message 29')).folder).toBe('Archive');
		await undoable(page, 'Move Messages');
		await list.hover();
		await page.keyboard.press('Control+z');
		await expect.poll(async () => (await bySubject(request, 'Message 29')).folder).toBe('INBOX');

		// X sends what's open to the Trash.
		const other = await bySubject(request, 'Message 28');
		await list.locator(`[data-message="${other.id}"]`).click();
		await page.keyboard.press('x');
		await expect.poll(async () => (await bySubject(request, 'Message 28')).folder).toBe('Trash');
	} finally {
		server.stop();
	}
});

test('a reply is written, saved to Drafts as it is typed, and sent; a new message to a contact', async ({ page, request }) => {
	const server = await mailServer(30);
	try {
		await account(request, server.url, server.smtp);
		const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
		await request.post('/api/contacts', { data: { address_book: book.id, given: 'Cy', family: 'Dean', emails: ['cy@dean.ca'] } });
		const list = await openMail(page);
		const plain = await bySubject(request, 'Message 29');

		// R: the engine makes the reply's draft, and it opens with the text above the quote.
		await list.locator(`[data-message="${plain.id}"]`).click();
		await list.hover();
		await page.keyboard.press('r');
		const writing = page.getByRole('region', { name: 'New message' });
		await expect(writing.getByRole('textbox', { name: 'Subject' })).toHaveValue('Re: Message 29');
		await expect(writing.getByRole('textbox', { name: 'The message' })).toBeFocused();
		await page.keyboard.type('Sounds good');
		await expect(writing.getByText('Saved in Drafts')).toBeVisible({ timeout: 10_000 });
		const drafts = await find(request, { accounts: 'work', folder: 'drafts' });
		expect(drafts.map((m) => m.subject)).toEqual(['Re: Message 29']);
		const draft = await (await request.get(`/api/mail/${drafts[0].id}`)).json();
		expect(draft.text).toMatch(/^Sounds good\n\n.*wrote:/s);

		// Ctrl+Enter sends it: the copy in Sent, the draft gone, the message answered.
		await page.keyboard.press('Control+Enter');
		await expect(writing).toBeHidden();
		await expect.poll(async () => (await find(request, { accounts: 'work', folder: 'sent' })).map((m) => m.subject)).toEqual(['Re: Message 29']);
		expect(await find(request, { accounts: 'work', folder: 'drafts' })).toEqual([]);
		expect(((await bySubject(request, 'Message 29')) as Message & { answered: boolean }).answered).toBe(true);

		// C: a new message, its recipient a contact suggested as the name's typed.
		await list.hover();
		await page.keyboard.press('c');
		await expect(writing.getByRole('textbox', { name: 'To' })).toBeFocused();
		await page.keyboard.type('cy');
		await page.getByRole('option', { name: /Cy Dean/ }).click();
		await expect(writing.getByRole('textbox', { name: 'To' })).toHaveValue('Cy Dean <cy@dean.ca>, ');
		await writing.getByRole('textbox', { name: 'Subject' }).fill('Lunch');
		await writing.getByRole('button', { name: 'Send' }).click();
		await expect(writing).toBeHidden();
		await expect.poll(async () => (await find(request, { accounts: 'work', folder: 'sent' })).map((m) => m.subject).sort()).toEqual(['Lunch', 'Re: Message 29']);
	} finally {
		server.stop();
	}
});

test('with no account, the folders offer Accounts and New Message says why rather than writing (QA-106)', async ({ page }) => {
	const list = await openMail(page);
	await expect(page.getByText('No mail yet: turn on Mail for an account in Preferences › Connections › Accounts.')).toBeVisible();
	await list.hover();
	await page.keyboard.press('c');
	await expect(page.locator('.toast-message', { hasText: 'No account has mail yet' })).toBeVisible();
	await expect(page.getByRole('textbox', { name: 'Subject' })).toHaveCount(0);
	await page.getByRole('button', { name: 'Open Accounts' }).click();
	await expect(page.getByRole('dialog', { name: 'Preferences' }).getByRole('tab', { name: 'Accounts', selected: true })).toBeVisible();
});

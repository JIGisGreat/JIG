/* The status bar's offline notice (docs/editors/window/status-bar.md#offline): an account whose mail
   and calendars are on servers that refuse every connection, as when the network goes, shows one
   "You appear to be offline", which goes with the account. Nothing reaches the internet: both are
   addresses on this machine with nothing listening. */

import { expect, test } from './fixtures.ts';

test('Every sync failing to connect is one offline notice in the status bar', async ({ page, request }) => {
	await page.goto('/');
	const notice = page.getByText('You appear to be offline', { exact: true });
	await expect(notice).toBeHidden();

	await request.put('/api/environment/WORK_PASSWORD', { data: { value: 'pw', secret: true } });
	// Made without its address, so nothing looks for its servers on the internet.
	await request.post('/api/accounts', { data: { kind: 'standard', email: '', name: 'Work' } });
	const changed = await request.patch('/api/accounts/work', {
		data: { email: 'me@example.com', uses: ['mail', 'calendars'], imap: 'imap://127.0.0.1:1', smtp: 'smtp://127.0.0.1:1', caldav: 'http://localhost:1/dav/' }
	});
	expect(changed.ok(), await changed.text()).toBe(true);
	// Mail synced now; the calendars are looked for by their loop, as the account changed.
	expect((await request.post('/api/mail-folders/sync', { data: {} })).ok()).toBe(false);

	await expect(notice).toBeVisible({ timeout: 15_000 });
	await notice.hover();
	await expect(page.getByText(/Can’t reach 127\.0\.0\.1, localhost\./)).toBeVisible();
	// Info has the one line, not one per sync.
	const entries = (await (await request.get('/api/log')).json()).entries as { message: string }[];
	expect(entries.filter((e) => e.message.startsWith('You appear to be offline'))).toHaveLength(1);
	expect(entries.filter((e) => e.message.startsWith('Couldn\'t sync'))).toHaveLength(0);

	// The account gone, so is the notice.
	expect((await request.delete('/api/accounts/work')).ok()).toBe(true);
	await expect(notice).toBeHidden();
});

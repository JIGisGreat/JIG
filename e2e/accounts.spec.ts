/* Preferences › Connections › Accounts (docs/communication/accounts.md#preferences--connections--accounts): adding an account
   from its email address, its calendars', contacts' and mail's servers found, its password kept as a variable, and Sign In opening the service's
   consent page in a new tab, which is answered here so nothing reaches Google. */

import { expect, test } from './fixtures.ts';

test('An account is added from its email address and a Google one signs in through its consent page', async ({ page, request }) => {
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('tab', { name: 'Connections', exact: true }).click();
	await expect(prefs.getByText('No accounts yet.')).toBeVisible();

	// iCloud's servers are known, so its card opens on its password.
	await prefs.getByRole('textbox', { name: 'Email Address' }).fill('me@icloud.com');
	await prefs.getByRole('button', { name: 'Add Account' }).click();
	await page.getByRole('menuitem', { name: 'Standard' }).click();
	const icloud = prefs.getByRole('group', { name: 'me@icloud.com' });
	await expect(icloud.getByRole('textbox', { name: 'CardDAV Address' })).toHaveValue('https://contacts.icloud.com/');
	await expect(icloud.getByRole('textbox', { name: 'IMAP Address' })).toHaveValue('imaps://imap.mail.me.com');
	await expect(icloud.getByText('No password')).toBeVisible();
	const password = icloud.getByLabel('Password', { exact: true });
	await expect(password).toBeFocused();
	await password.fill('app-password');
	await password.press('Enter');
	await expect(icloud.getByText('No password')).toBeHidden();
	const variables = (await (await request.get('/api/environment')).json()).variables as { name: string }[];
	expect(variables.some((v) => v.name === 'ME_ICLOUD_COM_PASSWORD')).toBe(true);

	// A Google account needs its client id, then signs in in a new tab.
	await prefs.getByRole('textbox', { name: 'Email Address' }).last().fill('me@gmail.com');
	await prefs.getByRole('button', { name: 'Add Account' }).click();
	await page.getByRole('menuitem', { name: 'Google' }).click();
	const google = prefs.getByRole('group', { name: 'me@gmail.com' });
	await expect(google.getByText('Needs Sign-in')).toBeVisible();
	await google.getByRole('textbox', { name: 'Client ID' }).fill('my-client');
	await google.getByRole('textbox', { name: 'Client ID' }).press('Enter');
	await page.context().route('https://accounts.google.com/**', (route) => route.fulfill({ body: 'Consent' }));
	const opened = page.context().waitForEvent('page');
	await google.getByRole('button', { name: 'Sign In' }).click();
	const consent = await opened;
	await consent.waitForURL(/accounts\.google\.com/);
	const asked = new URL(consent.url());
	expect(asked.searchParams.get('client_id')).toBe('my-client');
	expect(asked.searchParams.get('redirect_uri')).toBe(new URL('/api/accounts/oauth/callback', page.url()).href);
	expect(asked.searchParams.get('code_challenge_method')).toBe('S256');
	await consent.close();
});

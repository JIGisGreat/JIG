/* Signing in (docs/architecture/sign-in/signing-in.md#signing-in): the sign-in page for a browser
   without a session, and in place of the window when the session ends, the window drawn again as it
   was. With recovery codes, since the authenticator's code of the step setup used is refused. Setup
   itself can't be tried here: the suite's engine was set up before the tests (global-setup.ts).
   Preferences › Account's tokens and Environment's Secret box and rule, but not the account's
   changes, which the other tests' sign-ins would feel. */

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { expect, menu, openLayout, signedOutHere, test } from './fixtures.ts';

const account = () =>
	JSON.parse(readFileSync(join(process.env.JIG_E2E_HOME ?? '', 'account.json'), 'utf8')) as {
		username: string;
		password: string;
		recovery_codes: string[];
	};

const card = (page: Page) => page.getByRole('group', { name: 'Sign in' });

async function signIn(page: Page, username: string, password: string, code: string): Promise<void> {
	await card(page).getByRole('textbox', { name: 'Username' }).fill(username);
	await card(page).getByRole('textbox', { name: 'Password' }).fill(password);
	await card(page).getByRole('button', { name: 'Next' }).click();
	// After a wrong try the page is still asking for a recovery code.
	const field = card(page).getByRole('textbox', { name: 'Recovery code' });
	const other = card(page).getByRole('button', { name: 'Use a recovery code' });
	await expect(field.or(other)).toBeVisible();
	if (await other.isVisible()) await other.click();
	await field.fill(code);
	await card(page).getByRole('button', { name: 'Sign In' }).click();
}

test('signing in, and again in place of the window when the session ends (a81d)', async ({ page }) => {
	const { username, password, recovery_codes } = account();
	await signedOutHere(page);
	await page.goto('/');
	await expect(card(page)).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Top bar' })).toHaveCount(0);

	// The name in any case, and a recovery code as it's typed.
	await signIn(page, username.toUpperCase(), password, recovery_codes[0].toLowerCase());
	await expect(card(page)).toHaveCount(0);
	await expect(page.getByText('9 recovery codes left')).toBeVisible();
	await page.getByRole('tab', { name: 'Layout' }).click();

	// Signed out from elsewhere: the sign-in page alone, with nothing of the window on it.
	await page.evaluate(() => fetch('/api/account/sign-out', { method: 'POST' }));
	await expect(card(page)).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Top bar' })).toHaveCount(0);
	await expect(page.getByRole('tab', { name: 'Layout' })).toHaveCount(0);

	// A wrong code: the same answer as any wrong part, and the password asked again.
	await signIn(page, username, password, 'AAAAA-AAAAA');
	await expect(card(page)).toContainText('The username, password or code is wrong.');
	await expect(card(page).getByRole('textbox', { name: 'Password' })).toHaveValue('');

	await signIn(page, username, password, recovery_codes[1]);
	await expect(card(page)).toHaveCount(0);
	await expect(page.getByRole('tab', { name: 'Layout', selected: true })).toBeVisible();
	// The window follows the engine again: a change is announced to it.
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' })).toBeVisible();

	// Signing out by hand, from the JIG menu.
	await menu(page, 'JIG', 'Sign Out');
	await expect(card(page)).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Top bar' })).toHaveCount(0);
});

test('a wait after wrong tries keeps what was typed and counts down (QA-121)', async ({ page }) => {
	const { username, password } = account();
	await signedOutHere(page);
	// The engine's refusal before checking, stood in for, so no real wrong tries are counted.
	await page.route('**/api/account/sign-in', (route) => route.fulfill({
		status: 429,
		headers: { 'Retry-After': '3' },
		json: { detail: { message: 'Too many wrong tries: try again in 3 seconds', code: 'too_many_tries', retry_after: 3 } }
	}));
	await page.goto('/');
	await signIn(page, username, password, 'AAAAA-AAAAA');
	await expect(card(page)).toContainText('Too many wrong tries.');
	const field = card(page).getByRole('textbox', { name: 'Recovery code' });
	await expect(field).toHaveValue('AAAAA-AAAAA');
	const waiting = card(page).getByRole('button', { name: /^Try again in \d/ });
	await expect(waiting).toBeDisabled();
	const first = await waiting.textContent();
	await expect(waiting).not.toHaveText(first ?? '');
	// Over, the button is Sign In again, and the error goes.
	await expect(card(page).getByRole('button', { name: 'Sign In' })).toBeEnabled({ timeout: 5000 });
	await expect(card(page)).not.toContainText('Too many wrong tries.');
	await card(page).getByRole('button', { name: 'Back' }).click();
	await expect(card(page).getByRole('textbox', { name: 'Password' })).toHaveValue(password);
});

test('Preferences › Account makes and revokes a token, and Environment marks a secret (a81d)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Account', exact: true }).click();
	await expect(page.getByRole('group', { name: 'Account', exact: true })).toContainText(new RegExp(`${account().username}\\s+Signed in here`));
	await expect(page.getByRole('row').filter({ hasText: 'This browser' })).toHaveCount(1);

	// Sign Out Other Browsers asks for the password and a code again, and this one stays signed in.
	await page.getByRole('button', { name: 'Sign Out Other Browsers…' }).click();
	const others = page.getByRole('dialog', { name: 'Sign Out Other Browsers' });
	await others.getByLabel('Password', { exact: true }).fill(account().password);
	await others.getByRole('button', { name: 'Use a recovery code' }).click();
	await others.getByRole('textbox', { name: 'Recovery code' }).fill(account().recovery_codes[3]);
	await others.getByRole('button', { name: 'Sign Out Other Browsers' }).click();
	await expect(others).toHaveCount(0);
	await expect(page.getByRole('row').filter({ hasText: 'This browser' })).toHaveCount(1);

	// Shown once, working at once, refused once revoked; made in a card of its own, on its tab.
	await page.getByRole('tab', { name: 'API Tokens', exact: true }).click();
	await page.getByRole('textbox', { name: 'Name', exact: true }).fill('E2E script');
	await page.getByRole('button', { name: 'Make Token' }).click();
	// Made only given the password and a code again: a recovery code, as the step's is used.
	const asked = page.getByRole('dialog', { name: 'Make Token' });
	await asked.getByLabel('Password', { exact: true }).fill(account().password);
	await asked.getByRole('button', { name: 'Use a recovery code' }).click();
	await asked.getByRole('textbox', { name: 'Recovery code' }).fill(account().recovery_codes[2]);
	await asked.getByRole('button', { name: 'Make Token' }).click();
	await expect(asked).toHaveCount(0);
	const token = await page.locator('.tk-token').innerText();
	const asScript = () => fetch('http://localhost:5199/api/workflows', { headers: { authorization: `Bearer ${token}` } });
	expect((await asScript()).status).toBe(200);
	await expect(page.getByRole('row', { name: /E2E script\s+Today/ })).toBeVisible();
	await page.getByRole('button', { name: 'Revoke E2E script' }).click();
	await page.getByRole('button', { name: 'Revoke', exact: true }).click();
	// Revoking asks for the password and a code again too, so a session taken can't stop scripts.
	const revoking = page.getByRole('dialog', { name: 'Revoke Token' });
	await revoking.getByLabel('Password', { exact: true }).fill(account().password);
	await revoking.getByRole('button', { name: 'Use a recovery code' }).click();
	await revoking.getByRole('textbox', { name: 'Recovery code' }).fill(account().recovery_codes[4]);
	await revoking.getByRole('button', { name: 'Revoke Token' }).click();
	await expect(revoking).toHaveCount(0);
	await expect(page.getByRole('row', { name: /E2E script/ })).toHaveCount(0);
	expect((await asScript()).status).toBe(401);

	// Secret by the engine's rule: a key, but not an author's name.
	await page.getByRole('tab', { name: 'Environment', exact: true }).click();
	const value = page.getByLabel('Value', { exact: true });
	await page.getByRole('textbox', { name: 'Name', exact: true }).fill('GIT_AUTHOR_NAME');
	await expect(value).toHaveAttribute('type', 'text');
	await page.getByRole('textbox', { name: 'Name', exact: true }).fill('E2E_API_KEY');
	await expect(value).toHaveAttribute('type', 'password');

	// A name that doesn't look secret, marked so.
	await page.getByRole('textbox', { name: 'Name', exact: true }).fill('E2E_SETTING');
	await page.getByRole('textbox', { name: 'Value', exact: true }).fill('hidden');
	await page.locator('.ev-add').getByText('Secret').click();
	await page.getByRole('button', { name: 'Add', exact: true }).click();
	const secret = page.getByRole('checkbox', { name: 'E2E_SETTING is secret' });
	await expect(secret).toBeChecked();
	await expect(page.getByRole('textbox', { name: 'Value of E2E_SETTING' })).toHaveAttribute('type', 'password');
	await secret.click({ force: true });
	await expect(secret).not.toBeChecked();
	await page.getByRole('button', { name: 'Remove E2E_SETTING' }).click();
});

test('after the authenticator is removed on the machine, setup asks for a new one, not a new JIG', async ({ page }) => {
	// The engine's state as `jig reset-password --authenticator` leaves it, said in the page alone:
	// the suite's account stays as it is.
	await signedOutHere(page);
	await page.route((url) => url.pathname === '/api/account', async (route) => {
		const real = await (await route.fetch()).json();
		return route.fulfill({ json: { ...real, setup: true, authenticator_removed: true, signed_in: false } });
	});
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'Set up a new authenticator' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Set up JIG' })).toHaveCount(0);
});

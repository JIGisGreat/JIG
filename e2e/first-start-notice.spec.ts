/* The first-start notice (docs/architecture/safeguards/image-safety-check.md#the-notice): shown
   before anything else until I Understand is pressed, but sign-in once the account is set up. The suite's engine answered
   it in global-setup.ts, so the page is told it hasn't been; I Understand still asks the engine. */

import type { Request } from '@playwright/test';
import { expect, signedOutHere, test } from './fixtures.ts';

test('the notice shows first, and I Understand goes on to the window', async ({ page }) => {
	let asked = false;
	await page.route('**/api/notice', (route) =>
		route.request().method() === 'GET' && !asked ? route.fulfill({ json: { understood: null } }) : route.fallback()
	);
	let posted: Request | undefined;
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/api/notice')) [asked, posted] = [true, r];
	});
	await page.goto('/');
	const card = page.getByRole('group', { name: 'Before you start' });
	await expect(card).toBeVisible();
	await expect(card).toContainText('Use it within the law where you live.');
	await expect(page.getByRole('toolbar', { name: 'Top bar' })).toHaveCount(0);
	await card.getByRole('button', { name: 'I Understand' }).click();
	await expect(card).toHaveCount(0);
	// The engine was asked, with the editor's client header, which it takes the answer only with.
	expect(asked).toBe(true);
	expect(posted?.headers()['x-jig-client']).toBeTruthy();
	await expect(page.getByRole('toolbar', { name: 'Top bar' })).toBeVisible({ timeout: 30_000 });
	const kept = await (await page.request.get('/api/notice')).json();
	expect(kept.understood).toBeTruthy();
});

test('signed out once set up, sign-in comes first, as the notice is then answered signed in', async ({ page }) => {
	await signedOutHere(page);
	await page.route('**/api/notice', (route) =>
		route.request().method() === 'GET' ? route.fulfill({ json: { understood: null } }) : route.fallback()
	);
	await page.goto('/');
	await expect(page.getByRole('group', { name: 'Sign in' })).toBeVisible();
	await expect(page.getByRole('group', { name: 'Before you start' })).toHaveCount(0);
	// Answered without a session, it's refused.
	expect((await page.request.post('/api/notice', { headers: { 'x-jig-client': 'e2e' } })).status()).toBe(401);
});

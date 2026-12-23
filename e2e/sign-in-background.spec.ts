/* The sign-in screen's background
   (docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in): set in Preferences ›
   Themes › Background › Sign-in Screen, and drawn on the sign-in page, which the engine serves it
   to without a session; or All Editors' with Same as All Editors. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { APIRequestContext, Page } from '@playwright/test';
import { expect, menu, openLayout, signedOutHere, test } from './fixtures.ts';

// A 1×1 PNG.
const PNG = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
	'base64'
);

async function picture(request: APIRequestContext, name: string): Promise<void> {
	const health = await (await request.get('/api/health')).json();
	mkdirSync(health.paths.files, { recursive: true });
	writeFileSync(join(health.paths.files, name), PNG);
}

/** Preferences › Themes › Background, opened on its own. */
async function backgroundTab(page: Page) {
	await openLayout(page);
	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('tab', { name: 'Themes', exact: true }).click();
	await prefs.getByRole('tablist', { name: 'Themes tabs' }).getByRole('tab', { name: 'Background' }).click();
	return prefs;
}

/** Signed out, the page reloaded: the sign-in page. */
async function signedOut(page: Page) {
	await signedOutHere(page);
	await page.goto('/');
	const card = page.getByRole('group', { name: 'Sign in' });
	await expect(card).toBeVisible();
	return page.locator('.ac > .bd');
}

const saved = async (request: APIRequestContext) => JSON.stringify((await (await request.get('/api/layout')).json()).appearance ?? {});

test('the sign-in screen shows its own picture and effects, signed out (E85)', async ({ page, request }) => {
	await picture(request, 'sky.png');
	// Plain until something is picked.
	await signedOutHere(page);
	await page.goto('/');
	await expect(page.getByRole('group', { name: 'Sign in' })).toBeVisible();
	await expect(page.locator('.ac .bd')).toHaveCount(0);
	await page.context().addCookies((await request.storageState()).cookies);

	const prefs = await backgroundTab(page);
	const card = prefs.locator('[data-pref="themes/sign-in-background"]');
	await expect(card.getByText("Seen by anyone who reaches JIG's page")).toBeVisible();
	await expect(card.getByRole('checkbox', { name: 'Same as All Editors' })).not.toBeChecked();
	await card.getByRole('button', { name: 'Choose', exact: true }).click();
	await page.getByRole('textbox', { name: 'File' }).fill('sky.png');
	await page.getByRole('dialog').getByRole('button', { name: 'Use Picture', exact: true }).click();
	await card.getByRole('button', { name: 'Add Effect' }).click();
	await page.getByRole('menuitem', { name: 'Grid', exact: true }).click();
	await expect.poll(() => saved(request)).toMatch(/"sign_in":\{"picture":"background-[^"]+","layers":\[\{[^\]]*"effect":"grid"/);
	// All Editors' is left alone.
	await expect(page.locator('[data-area] .bd-picture')).toHaveCount(0);

	const backdrop = await signedOut(page);
	await expect(backdrop.locator('.bd-picture')).toHaveAttribute('style', /\/api\/sign-in\/background\/picture\?v=background-/);
	await expect(backdrop.locator('.bd-dim')).toHaveAttribute('style', /opacity: 0\.5/);
	await expect(backdrop.locator('.bd-layer')).toHaveCount(1);
	// Over it, the card still reads.
	await expect(page.getByRole('textbox', { name: 'Username' })).toBeVisible();
});

test("Same as All Editors shows All Editors' background on the sign-in screen (E85)", async ({ page, request }) => {
	const prefs = await backgroundTab(page);
	const all = prefs.locator('[data-pref="themes/background"]');
	await all.getByRole('button', { name: 'Add Effect' }).click();
	await page.getByRole('menuitem', { name: 'Snow', exact: true }).click();
	const card = prefs.locator('[data-pref="themes/sign-in-background"]');
	await card.locator('label').filter({ hasText: 'Same as All Editors' }).click();
	// Its own fields give way to All Editors'.
	await expect(card.getByRole('button', { name: 'Add Effect' })).toHaveCount(0);
	await expect.poll(() => saved(request)).toContain('"sign_in_same":true');

	const backdrop = await signedOut(page);
	await expect(backdrop.locator('.bd-picture')).toHaveCount(0);
	await expect(backdrop.locator('.bd-layer canvas')).toHaveCount(1);
});

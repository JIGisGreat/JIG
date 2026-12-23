/* The window's theme (docs/editors/preferences/themes.md): picked in Preferences › Themes, put
   over the design system's variables, kept in this browser for the next load, and a primary and
   accent picked before themes made a theme of their own. */

import { expect, menu, openLayout, test, putLayout } from './fixtures.ts';

test("the window's theme is picked in Themes, kept for the next load, and a primary and accent picked before become one (268d)", async ({ page, request }) => {
	const primary = () => page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--primitive-primary-500').trim());
	const sky = () => page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--primitive-sky-500').trim());
	await openLayout(page);
	await menu(page, 'Edit', /^Preferences/);
	await page.getByRole('dialog').getByRole('tab', { name: 'Themes', exact: true }).click();
	const blue = await primary();
	await page.getByRole('combobox', { name: 'Theme', exact: true }).click();
	await page.getByRole('option', { name: /^Slate/ }).click();
	await expect.poll(primary).toBe(await sky());
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).appearance?.theme_id).toBe('slate');

	// Drawn in it again from this browser's copy, before the themes load: held back, only the
	// copy can draw it, and without the copy the window is JIG Default's until they come.
	const sky500 = await sky();
	await page.route('**/api/themes', () => {});
	await page.reload();
	await expect.poll(primary).toBe(sky500);
	await page.evaluate(() => localStorage.removeItem('jig-theme'));
	await page.reload();
	await expect.poll(primary).toBe(blue);
	await page.unroute('**/api/themes');
	await page.reload();
	await expect.poll(primary).toBe(sky500);

	// A layout saved before themes, with its own primary: it becomes My Colours, picked.
	const saved = await (await request.get('/api/layout')).json();
	saved.appearance = { ...saved.appearance, theme_id: null, primary: 'teal' };
	// This browser's copies, not the page's key, which the window's requests need.
	await page.evaluate(() => Object.keys(localStorage).filter((k) => k !== 'jig.session').forEach((k) => localStorage.removeItem(k)));
	await putLayout(page, request, saved);
	await page.reload();
	await expect.poll(async () => (await (await request.get('/api/themes')).json()).themes.find((x: { name: string }) => x.name === 'My Colours')?.palettes).toEqual({ primary: 'teal', accent: 'rose', neutral: 'neutral' });
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).appearance?.primary).toBeNull();
	const teal = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--primitive-teal-500').trim());
	await expect.poll(primary).toBe(teal);
	expect(teal).not.toBe(blue);
});

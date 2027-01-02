/* A site in more than one language (docs/library/sites/languages.md): Other Languages set in the
   Settings view, then a Page's translation made from its row's right-click, a draft under the
   language's prefix, and undone; a Language Switcher published and on the canvas, and the Sites
   editor's rows marked and filtered by language. What the engine does with them is its tests'
   (engine/tests/test_site_language.py, test_site_language_published.py). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; languages: string[]; translations: Record<string, { language: string; of: string }>; drafts: { layout: string; address: string; title: string }[] };

async function openSites(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

test('Other Languages in Settings, and a Page’s translation made from its right-click (E158)', async ({ page }) => {
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Bilingual', language: 'en-CA' } })).json()) as Site;
	const made = await page.request.post(`/api/sites/${site.id}/pages/new`, { data: { name: 'About', address: '/about/' } });
	expect(made.ok(), await made.text()).toBe(true);
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;
	const area = await openSites(page);

	// Other Languages, typed as tags separated by commas.
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Settings/ }).click();
	const other = area.getByRole('textbox', { name: 'Other Languages' });
	await other.fill('FR');
	await other.press('Tab');
	await expect.poll(async () => (await got()).languages).toEqual(['fr']);
	await expect(other).toHaveValue('fr');

	// Names by Language: Posts called Articles on the French pages.
	await area.getByRole('tab', { name: 'Posts', exact: true }).click();
	const named = area.getByRole('textbox', { name: 'Posts in Français' });
	await named.fill('Articles');
	await named.press('Tab');
	const names = async () => ((await got()) as Site & { type_names?: unknown }).type_names;
	await expect.poll(names).toEqual({ posts: { fr: 'Articles' } });

	// New Translation from About's right-click: About (fr), a draft at /fr/about/.
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Pages/ }).click();
	const row = (title: string) => area.getByRole('option').filter({ has: page.locator('.sr-title').getByText(title, { exact: true }) });
	await row('About').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'New Translation' }).hover();
	await page.getByRole('menuitem', { name: /^Français/ }).click();
	await expect(row('About (fr)')).toContainText('/fr/about/');
	expect((await got()).drafts.map((d) => d.address).sort()).toEqual(['/about/', '/fr/about/']);
	// Its row is selected, and a toast offers to rename it or open it.
	await expect(row('About (fr)')).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByText('Made “About (fr)”, a copy to translate')).toBeVisible();
	await expect(page.locator('.toast-action', { hasText: 'Open in Layout Editor' })).toBeVisible();

	// Undone, the copy is gone; redone, it's the same Page again, and its language set.
	const made_as = (await got()).drafts.find((d) => d.title === 'About (fr)')!.layout;
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect(row('About (fr)')).toHaveCount(0);
	expect((await got()).drafts.map((d) => d.title)).toEqual(['About']);
	await page.keyboard.press('Control+Shift+z');
	await expect(row('About (fr)')).toContainText('/fr/about/');
	expect((await got()).drafts.find((d) => d.title === 'About (fr)')!.layout).toBe(made_as);

	// The sidebar shows its language and original, and lists its other version.
	await row('About (fr)').click();
	await area.hover();
	if (!(await page.getByRole('combobox', { name: /^Translation Of/ }).isVisible())) await page.keyboard.press('n');
	await expect(page.getByRole('combobox', { name: /^Language/ })).toContainText('Français');
	await expect(page.getByRole('combobox', { name: /^Translation Of/ })).toContainText('About');
	await expect(page.getByRole('group', { name: 'Other Versions' })).toContainText('About · English (Canada)');

	// No longer a translation: Set Translation, and undone.
	const of = async () => Object.values((await got()).translations)[0]?.of;
	await page.getByRole('combobox', { name: /^Translation Of/ }).click();
	await page.getByRole('option', { name: 'None', exact: true }).click();
	await expect.poll(of).toBe('');
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect.poll(of).toMatch(/^page:/);
	await expect.poll(async () => (await got()).drafts.map((d) => d.address).sort()).toEqual(['/about/', '/fr/about/']);
});

const s = (value: unknown) => ({ kind: 'static', value });
const raw = async (page: Page, folder: string, at: string) => (await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${at}index.html`)}`)).text();

test('a Language Switcher links a page’s versions, and the Sites editor marks and filters rows by language (E159)', async ({ page }) => {
	await openLayout(page);
	const made = await page.request.post('/api/sites', { data: { name: 'Switching', language: 'en-CA', languages: ['fr'] } });
	const site = (await made.json()) as Site & { folder: string };
	const welcome = await page.request.post('/api/layouts', {
		data: { type: 'page', name: 'Welcome', components: [{ id: 'ls', type: 'languageswitch', props: {} }, { id: 't', type: 'text', props: { text: s('Hello') } }] }
	});
	const key = ((await welcome.json()) as { key: string }).key;
	expect((await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: key, address: '/' } })).ok()).toBe(true);
	const fr = (await (await page.request.post(`/api/sites/${site.id}/translations/new`, { data: { of: key, language: 'fr' } })).json()) as { layout: string };
	expect((await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: fr.layout, address: '/fr/' } })).ok()).toBe(true);

	// Published, each version links the other by its own name; the original is drawn again for it.
	await expect.poll(async () => raw(page, site.folder, '/'), { timeout: 30_000 }).toContain('href="./fr/"');
	const french = await raw(page, site.folder, '/fr/');
	expect(french).toMatch(/<a[^>]*href="\.\.\/"[^>]*hreflang="en-CA"/);
	expect(french).toMatch(/aria-current="page"[^>]*>Français</);
	// Read out in the page's language.
	expect(french).toContain('aria-label="Langues"');
	expect(await raw(page, site.folder, '/')).toContain('aria-label="Languages"');

	// On the canvas, the site's languages, the Page's own marked.
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Welcome', exact: true }).first().click();
	const switcher = page.locator('[data-wc="ls"] nav');
	await expect(switcher.locator('[aria-current="page"]')).toHaveText(/English/);
	await expect(switcher).toContainText('Français');

	// The Sites editor marks each row's language, and its filter shows one.
	await page.getByRole('button', { name: 'Editor type: Layout Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	const header = page.getByRole('toolbar', { name: 'Sites header' });
	await header.getByRole('button', { name: /^Browse sites$/i }).click();
	await page.getByRole('menuitem', { name: 'Switching', exact: true }).click();
	const row = (title: string) => area.getByRole('option').filter({ has: page.locator('.sr-title').getByText(title, { exact: true }) });
	await expect(row('Welcome (fr)').getByText('FR', { exact: true })).toBeVisible();
	await expect(row('Welcome').getByText('EN', { exact: true })).toBeVisible();
	await header.getByRole('button', { name: 'Filter', exact: true }).click();
	await page.getByRole('dialog', { name: 'Filter' }).getByRole('combobox', { name: /^Language/ }).click();
	await page.getByRole('option', { name: 'Français', exact: true }).click();
	await page.keyboard.press('Escape');
	await expect(row('Welcome')).toHaveCount(0);
	await expect(row('Welcome (fr)')).toBeVisible();
});

test('a translation moved to an address typed without its prefix is undone and redone', async ({ page }) => {
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Moving', language: 'en-CA', languages: ['fr'] } })).json()) as Site & { pages: { address: string }[] };
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site & { pages: { address: string }[] };
	const layout = await page.request.post('/api/layouts', { data: { type: 'page', name: 'À propos', components: [{ id: 't', type: 'text', props: { text: s('Bonjour') } }] } });
	const key = ((await layout.json()) as { key: string }).key;
	// A new Page's site and address under /fr/ make it French.
	expect((await page.request.post('/api/sites/page-site', { data: { layout: key, site: site.id, address: '/fr/about/' } })).ok()).toBe(true);
	expect((await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: key, address: '/fr/about/' } })).ok()).toBe(true);
	const addresses = async () => (await got()).pages.map((p) => p.address);
	const area = await openSites(page);
	const header = page.getByRole('toolbar', { name: 'Sites header' });
	await header.getByRole('button', { name: /^Browse sites$/i }).click();
	await page.getByRole('menuitem', { name: 'Moving', exact: true }).click();
	await area.getByRole('option').filter({ hasText: 'À propos' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Move…' }).click();
	const dialog = page.getByRole('dialog', { name: /^Move/ });
	await dialog.getByRole('textbox', { name: 'New Address' }).fill('/a-propos/');
	await expect(dialog.getByRole('status')).toHaveText('It goes to /fr/a-propos/');
	await dialog.getByRole('button', { name: 'Move', exact: true }).click();
	await expect.poll(addresses).toEqual(['/fr/a-propos/']);
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect.poll(addresses).toEqual(['/fr/about/']);
	await page.keyboard.press('Control+Shift+z');
	await expect.poll(addresses).toEqual(['/fr/a-propos/']);
});

test('a translation given to another site gets its original back on undo', async ({ page }) => {
	const make = async (name: string) => (await (await page.request.post('/api/sites', { data: { name, language: 'en-CA', languages: ['fr'] } })).json()) as Site;
	const from = await make('Leaving');
	await make('Joining');
	const got = async () => (await (await page.request.get(`/api/sites/${from.id}`)).json()) as Site;
	const about = (await (await page.request.post(`/api/sites/${from.id}/pages/new`, { data: { name: 'About', address: '/about/' } })).json()) as { layout: string };
	const fr = (await (await page.request.post(`/api/sites/${from.id}/translations/new`, { data: { of: about.layout, language: 'fr' } })).json()) as { layout: string };
	const entry = { language: 'fr', of: `page:${about.layout}` };
	const area = await openSites(page);
	await page.getByRole('toolbar', { name: 'Sites header' }).getByRole('button', { name: /^Browse sites$/i }).click();
	await page.getByRole('menuitem', { name: 'Leaving', exact: true }).click();
	await area.locator(`[data-key="${fr.layout}"]`).click();
	await area.hover();
	const other = page.getByRole('combobox', { name: /^Site/ });
	if (!(await other.isVisible())) await page.keyboard.press('n');
	await other.click();
	await page.getByRole('option', { name: 'Joining', exact: true }).click();
	await expect.poll(async () => (await got()).translations[`page:${fr.layout}`]).toBeUndefined();
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await got()).translations[`page:${fr.layout}`]).toEqual(entry);
	await expect.poll(async () => (await got()).drafts.map((d) => d.address).sort()).toEqual(['/about/', '/fr/about/']);
});

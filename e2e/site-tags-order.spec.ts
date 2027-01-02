/* The Sites editor's Tags view, Pages' Order, Settings in tabs, columns resized, renaming in place
   and a site's Language (docs/editors/sites/the-editor.md#views, list-and-sidebar.md#order,
   settings.md#settings, docs/library/sites/publishing-basics.md#language), in a Simple Site: its
   sample post's tag listed and renamed, a Page dragged before another, a Page renamed by F2, the
   Address column made wider and kept, and a page published in the site's Language. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; key: string; folder: string; order?: Record<string, number>; drafts: { layout: string; title: string }[] };

async function simpleSite(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await area.getByRole('button', { name: 'New Simple Site', exact: true }).click();
	await page.getByRole('dialog', { name: 'New Simple Site' }).getByRole('button', { name: 'Create', exact: true }).click();
	const site = async () => ((await (await page.request.get('/api/sites')).json()) as { sites: Site[] }).sites[0];
	await expect.poll(async () => (await site())?.drafts.length).toBe(2);
	return { area, site, views: page.getByRole('tablist', { name: 'Views' }) };
}

test('the Tags view lists a tag and renames it, and Settings has its fields in tabs (E146)', async ({ page }) => {
	const { area, site, views } = await simpleSite(page);
	const s = await site();
	await expect(views.getByRole('tab', { name: /^Tags/ })).toContainText('1');
	await views.getByRole('tab', { name: /^Tags/ }).click();
	const row = area.getByRole('option').filter({ hasText: 'sample' });
	await expect(row).toBeVisible();
	await expect(row).toContainText('1');

	// F2 over the list renames it in place, in every post.
	await row.click();
	await area.hover();
	await page.keyboard.press('F2');
	const field = area.getByRole('textbox', { name: 'New name' });
	await field.fill('Examples');
	await field.press('Enter');
	await expect(area.getByRole('option').filter({ hasText: 'Examples' })).toBeVisible();
	await page.screenshot({ path: '.scratch/e146/tags-after.png' });
	await expect
		.poll(async () => ((await (await page.request.get(`/api/sites/${s.id}/posts`)).json()) as { posts: { tags?: string[] }[] }).posts[0]?.tags)
		.toEqual(['Examples']);
	// Posts no longer lists tag pages: only the sample post.
	await views.getByRole('tab', { name: /^Posts/ }).click();
	await expect(area.getByRole('option')).toHaveCount(1);

	// Settings: four tabs, each with its own cards' fields.
	await views.getByRole('tab', { name: /^Settings/ }).click();
	const tabs = area.getByRole('tablist', { name: 'Site Settings tabs' });
	await expect(tabs.getByRole('tab')).toHaveText(['Site', 'Pages', 'Posts', 'Sharing']);
	await expect(area.getByRole('textbox', { name: 'Language', exact: true })).toBeVisible();
	await page.screenshot({ path: '.scratch/e146/settings-after.png' });
	await tabs.getByRole('tab', { name: 'Posts' }).click();
	await expect(area.getByRole('textbox', { name: 'Post Address' })).toHaveValue('/{year}/{slug}/');
	await tabs.getByRole('tab', { name: 'Sharing' }).click();
	await expect(area.getByText('Source Code Link')).toBeVisible();
	await tabs.getByRole('tab', { name: 'Pages' }).click();
	await expect(area.getByText('Page Template').first()).toBeVisible();
});

test('a Page dragged among its siblings sets their Order, F2 renames one, columns keep their width, and a page says its Language (E146)', async ({ page }) => {
	const { area, site, views } = await simpleSite(page);
	const s = await site();
	const made = await page.request.post(`/api/sites/${s.id}/pages/new`, { data: { name: 'Contact' } });
	expect(made.ok(), await made.text()).toBe(true);
	const title = (r: string) => area.getByRole('option').filter({ has: page.locator('.sr-title').getByText(r, { exact: true }) });
	const titles = () => area.getByRole('option').locator('.sr-title');
	// By Order, all 0, then title.
	await expect(titles()).toHaveText(['About', 'Contact', 'Home']);

	// Home dragged onto About's top half goes before it: 1, 2, 3, and the list follows.
	const about = title('About');
	const box = (await about.boundingBox())!;
	await title('Home').dragTo(about, { targetPosition: { x: box.width / 2, y: 2 } });
	await expect(titles()).toHaveText(['Home', 'About', 'Contact']);
	const home = s.drafts.find((d) => d.title === 'Home')!.layout;
	const aboutKey = s.drafts.find((d) => d.title === 'About')!.layout;
	await expect.poll(async () => (await site()).order?.[home]).toBe(1);
	expect((await site()).order?.[aboutKey]).toBe(2);
	// One undo puts it back.
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect(titles()).toHaveText(['About', 'Contact', 'Home']);
	await page.keyboard.press('Control+Shift+z');
	await expect(titles()).toHaveText(['Home', 'About', 'Contact']);

	// F2 renames the Page selected.
	await title('Contact').click();
	await area.hover();
	await page.keyboard.press('F2');
	const field = area.getByRole('textbox', { name: 'New name' });
	await field.fill('Write to Us');
	await field.press('Enter');
	await expect(title('Write to Us')).toBeVisible();
	await page.screenshot({ path: '.scratch/e146/pages-after.png' });

	// The Address column made wider keeps its width through another view.
	const heading = area.locator('.lv-head').filter({ hasText: 'Address' });
	const before = (await heading.boundingBox())!;
	// The headings are one row, the list's tracks a valid template.
	expect((await area.locator('.lv-head').filter({ hasText: 'Date' }).boundingBox())!.y).toBe(before.y);
	expect(before.width).toBeLessThan(400);
	const edge = heading.locator('[data-column-edge]');
	const e = (await edge.boundingBox())!;
	await page.mouse.move(e.x + e.width / 2, e.y + e.height / 2);
	await page.mouse.down();
	await page.mouse.move(e.x - 60, e.y + e.height / 2, { steps: 5 });
	await page.mouse.up();
	await expect.poll(async () => (await heading.boundingBox())!.width).toBeGreaterThan(before.width + 30);
	const wider = (await heading.boundingBox())!.width;
	await views.getByRole('tab', { name: /^Templates/ }).click();
	await views.getByRole('tab', { name: /^Pages/ }).click();
	await expect.poll(async () => Math.round((await heading.boundingBox())!.width)).toBe(Math.round(wider));

	// The site's Language, set in Settings, is what a published page's html lang says.
	await views.getByRole('tab', { name: /^Settings/ }).click();
	const language = area.getByRole('textbox', { name: 'Language', exact: true });
	await language.fill('fr-ca');
	await language.press('Enter');
	await expect.poll(async () => ((await site()) as Site & { language?: string }).language).toBe('fr-CA');
	const done = await page.request.post(`/api/sites/${s.id}/pages`, { data: { layout: home, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	const html = await (await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${s.folder}/index.html`)}`)).text();
	expect(html).toContain('<html lang="fr-CA"');
});

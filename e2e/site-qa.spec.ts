/* Sites fixes from a walk through building a site: the Pages list keeps its titles' room, a draft
   isn't offered Unpublish, Publish a Page… opens with the row's Page and says which Page it
   replaces, kept as a draft (docs/editors/sites/list-and-sidebar.md#the-list); deleting a template a
   site uses asks first and takes it out of the site in one undo step
   (docs/library/sites/building-a-site.md#what-a-site-uses); and a sidebar too wide for its area
   leaves a hint that N or a click shows it by (docs/editors/window/toolbar-and-sidebar.md). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; key: string; page_template: string | null; pages: { address: string; layout: string }[]; drafts: { layout: string; title: string; address: string }[] };

const made = async (page: Page, path: string, data: unknown) => {
	const res = await page.request.post(path, { data });
	expect(res.ok(), await res.text()).toBe(true);
	return res.json();
};

async function openSites(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	return page.getByRole('region', { name: 'Pages and posts', exact: true });
}

test('Publish a Page… starts from the row, replaces a Page as a draft; drafts aren’t unpublished', async ({ page }) => {
	const home = (await made(page, '/api/layouts', { type: 'page', name: 'Home' })) as { key: string };
	const site = (await made(page, '/api/sites', { name: 'Allotment' })) as Site;
	await made(page, `/api/sites/${site.id}/pages`, { layout: home.key, address: '/' });
	const about = ((await made(page, `/api/sites/${site.id}/pages/new`, { name: 'About Us' })) as { layout: string }).layout;
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;

	const area = await openSites(page);
	// The title keeps its room beside the other columns.
	const title = area.locator('[data-key="/"] .sr-title');
	await expect(title).toHaveText('Home');
	expect((await title.locator('xpath=..').boundingBox())?.width ?? 0).toBeGreaterThan(100);

	// A draft has nothing to take down.
	const draft = area.locator(`[data-key="${about}"]`);
	await draft.click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Unpublish…', exact: true })).toBeDisabled();
	await page.getByRole('menuitem', { name: 'Publish a Page…', exact: true }).click();

	// It opens with that row's Page and its draft address; at /, it names the Page it replaces.
	const dialog = page.getByRole('dialog', { name: 'Publish a Page' });
	await expect(dialog.getByRole('combobox', { name: 'Page' })).toContainText('About Us');
	const address = dialog.getByRole('textbox', { name: 'Address' });
	await expect(address).toHaveValue('/about-us/');
	await address.fill('/');
	await expect(dialog.getByText('“Home” is published at /', { exact: false })).toBeVisible();
	await dialog.getByRole('button', { name: 'Publish', exact: true }).click();
	await expect(dialog).toHaveCount(0);

	// About Us is the home now, and Home is a draft of the site again.
	await expect.poll(async () => (await got()).pages.find((p) => p.address === '/')?.layout).toBe(about);
	expect((await got()).drafts.map((d) => [d.title, d.address])).toEqual([['Home', '/home/']]);
	await expect(area.locator(`[data-key="${home.key}"]`)).toContainText('Draft');
});

test('deleting a template a site uses asks first, clears it from the site, and is undone whole', async ({ page }) => {
	const template = (await made(page, '/api/layouts', { type: 'web_template', name: 'Plain Template' })) as { key: string };
	const site = (await made(page, '/api/sites', { name: 'Garden Notes' })) as Site;
	expect((await page.request.patch(`/api/sites/${site.id}`, { data: { page_template: template.key } })).ok()).toBe(true);
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;
	const layouts = async () => ((await (await page.request.get('/api/layouts')).json()) as { layouts: { key: string }[] }).layouts.map((l) => l.key);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Plain Template' }).click();
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await header.getByRole('button', { name: 'Layout', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();

	// Asked, naming the site; deleted, the site has no Page Template.
	const asked = page.getByRole('dialog', { name: '“Plain Template” is in use. Delete it anyway?' });
	await expect(asked).toContainText('“Garden Notes”’s Page Template');
	await asked.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(layouts).not.toContain(template.key);
	expect((await got()).page_template).toBeNull();

	// One undo puts both back.
	await header.hover();
	await page.keyboard.press('Control+z');
	await expect.poll(layouts).toContain(template.key);
	await expect.poll(async () => (await got()).page_template).toBe(template.key);
});

test('a sidebar too wide for its area leaves a hint, and N shows it over the editor', async ({ page }) => {
	await made(page, '/api/sites', { name: 'Allotment' });
	await page.setViewportSize({ width: 600, height: 850 });
	const area = await openSites(page);
	const hint = page.getByRole('button', { name: 'Show the sidebar (N)' });
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(hint).toBeVisible();
	await expect(sidebar).toBeHidden();

	await area.hover();
	await page.keyboard.press('n');
	await expect(sidebar).toBeVisible();
	await expect(hint).toHaveCount(0);
	// N again closes it, as ever.
	await area.hover({ position: { x: 20, y: 20 } });
	await page.keyboard.press('n');
	await expect(sidebar).toHaveCount(0);
});

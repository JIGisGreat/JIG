/* What the Sites editor asks before it's done (docs/editors/sites/list-and-sidebar.md#the-list): Unpublish…, Delete
   Page… and Delete Site…, each confirmed and taking effect, as they didn't when the dialog cleared
   what it acted on before acting; Delete Page… undone puts the Page back as a draft. */

import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; key: string; pages: { address: string }[]; drafts: { layout: string; title: string }[] };

test('Unpublish…, Delete Page… and Delete Site… ask first, then do it; Delete Page is undone', async ({ page }) => {
	const home = (await (await page.request.post('/api/layouts', { data: { type: 'page', name: 'Home' } })).json()) as { key: string };
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as Site;
	expect((await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: home.key, address: '/' } })).ok()).toBe(true);
	const made = await page.request.post(`/api/sites/${site.id}/pages/new`, { data: { name: 'About' } });
	expect(made.ok(), await made.text()).toBe(true);
	const about = ((await made.json()) as { layout: string }).layout;
	// About drawn in a template of its own, which deleting it and Undo keep.
	const own = (await (await page.request.post('/api/layouts', { data: { type: 'web_template', name: 'Own' } })).json()) as { key: string };
	const id = about.replace(/^layout:/, '');
	expect((await page.request.patch(`/api/layouts/${id}`, { data: { template: own.key } })).ok()).toBe(true);
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	const confirm = async (title: RegExp, label: string) => {
		const dialog = page.getByRole('dialog', { name: title });
		await expect(dialog).toBeVisible();
		await dialog.getByRole('button', { name: label, exact: true }).click();
		await expect(dialog).toHaveCount(0);
	};

	// Unpublished: Home is a draft again.
	const published = area.locator('[data-key="/"]');
	await expect(published).toContainText('Published');
	await published.click({ button: 'right' });
	// Delete Page is greyed on a published one, saying why.
	const greyed = page.getByRole('menuitem', { name: 'Delete Page…', exact: true });
	await expect(greyed).toBeDisabled();
	await expect(greyed).toHaveAttribute('data-tooltip', /^It’s published: unpublish it first/);
	await page.getByRole('menuitem', { name: 'Unpublish…', exact: true }).click();
	await confirm(/^Unpublish/, 'Unpublish');
	await expect.poll(async () => (await got()).pages.length).toBe(0);
	await expect.poll(async () => (await got()).drafts.map((d) => d.title).sort()).toEqual(['About', 'Home']);

	// About deleted, its layout with it; Undo brings it back as the site's draft.
	const draft = area.locator(`[data-key="${about}"]`);
	await expect(draft).toContainText('Draft');
	await draft.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Page…', exact: true }).click();
	await confirm(/About/, 'Delete');
	await expect(draft).toHaveCount(0);
	const layouts = async () => ((await (await page.request.get('/api/layouts')).json()) as { layouts: { key: string }[] }).layouts.map((l) => l.key);
	expect(await layouts()).not.toContain(about);
	expect((await got()).drafts.map((d) => d.title)).toEqual(['Home']);
	await area.hover();
	await page.keyboard.press('Control+z');
	await expect(draft).toContainText('Draft');
	expect(await layouts()).toContain(about);
	expect(((await (await page.request.get(`/api/layouts/${id}`)).json()) as { template: string }).template).toBe(own.key);
	expect((await got()).drafts.map((d) => d.title).sort()).toEqual(['About', 'Home']);

	// The site deleted from the Site menu.
	await page.getByRole('toolbar', { name: 'Sites header' }).getByRole('button', { name: 'Site', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Delete Site…', exact: true }).click();
	await confirm(/Allotment/, 'Delete Site');
	await expect.poll(async () => ((await (await page.request.get('/api/sites')).json()) as { sites: Site[] }).sites.length).toBe(0);
	await expect(area.getByText('No sites yet', { exact: false })).toBeVisible();
});

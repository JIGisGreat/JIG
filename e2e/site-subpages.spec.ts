/* Subpages (E139, docs/library/sites/a-site.md#subpages): in a Simple Site, Team put under About
   with the Pages list's Move Under, shown as a tree that folds; published, Team is at /about/team/
   with its breadcrumbs from Home; About moved to /company/ in its sidebar takes Team along, leaving
   redirects, and the links to both follow. The site is read back from its folder, as the public
   server would serve it (site-links.spec.ts). */

import type { Page } from '@playwright/test';
import { expect, openLayout, sessionHeaders, test } from './fixtures.ts';

type Site = { id: string; key: string; folder: string; parents: Record<string, string>; redirects: Record<string, string>; pages: { address: string }[]; drafts: { layout: string; address: string; title: string }[] };

async function served(page: Page, folder: string) {
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`, { headers: sessionHeaders() });
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

test('a subpage is under its parent in a tree, published under its address with breadcrumbs, and moves with it (E139)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await area.getByRole('button', { name: 'New Simple Site', exact: true }).click();
	await page.getByRole('dialog', { name: 'New Simple Site' }).getByRole('button', { name: 'Create', exact: true }).click();
	const site = async () => ((await (await page.request.get('/api/sites')).json()) as { sites: Site[] }).sites[0];
	await expect.poll(async () => (await site())?.drafts.length).toBe(2);
	const s = await site();
	const about = s.drafts.find((d) => d.title === 'About')!.layout;
	const home = s.drafts.find((d) => d.title === 'Home')!.layout;
	const made = await page.request.post(`/api/sites/${s.id}/pages/new`, { data: { name: 'Team' } });
	expect(made.ok(), await made.text()).toBe(true);
	const team = ((await made.json()) as { layout: string }).layout;

	// Put under About from its right-click: it goes to /about/team/, a row under About's.
	const row = (title: string) => area.getByRole('option').filter({ has: page.locator('.sr-title').getByText(title, { exact: true }) });
	await expect(row('Team')).toBeVisible();
	await row('Team').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Move Under' }).hover();
	await page.getByRole('menuitem', { name: /^About/ }).click();
	await expect(row('Team')).toContainText('/about/team/');
	await expect(row('Team')).toHaveAttribute('aria-level', '2');
	await expect(row('About')).toHaveAttribute('aria-expanded', 'true');
	expect((await site()).parents).toEqual({ [team]: about });

	// Folded away and shown again; a search shows Team under About.
	await row('About').locator('.ta-button').click();
	await expect(row('Team')).toHaveCount(0);
	await expect(row('About')).toHaveAttribute('aria-expanded', 'false');
	await row('About').locator('.ta-button').click();
	await expect(row('Team')).toBeVisible();
	// The arrow is a button at least as big as the row's icon, once its turn has finished.
	const arrow = row('About').locator('.ta-button');
	await expect(arrow.locator('svg')).toHaveCSS('rotate', '90deg');
	await page.waitForTimeout(400);
	const box = (await arrow.boundingBox())!;
	expect(box.width).toBeGreaterThanOrEqual(16);
	await page.screenshot({ path: '.scratch/e139/tree-after.png' });

	// Published: Team under About's address, its breadcrumbs Home, About, Team.
	for (const [layout, at] of [[home, '/'], [about, '/about/'], [team, '/about/team/']]) {
		const done = await page.request.post(`/api/sites/${s.id}/pages`, { data: { layout, address: at } });
		expect(done.ok(), await done.text()).toBe(true);
	}
	// Read in a tab of its own, the editor kept in this one.
	const reader = await page.context().newPage();
	await served(reader, s.folder);
	await reader.goto('http://site.test/about/team/');
	// A trail: a nav named Breadcrumbs, links to Home and About, Team last as plain text for the page.
	const crumbs = reader.getByRole('navigation', { name: 'Breadcrumbs' });
	await expect(crumbs.getByRole('link')).toHaveText(['Home', 'About']);
	await expect(crumbs.locator('[aria-current="page"]')).toHaveText('Team');
	await expect(crumbs.getByRole('link', { name: 'Team' })).toHaveCount(0);
	await expect(crumbs.getByRole('link', { name: 'About' })).toHaveAttribute('href', '../../about/');
	await reader.screenshot({ path: '.scratch/e139/breadcrumbs-after.png' });
	// A page at the top shows none.
	await reader.goto('http://site.test/about/');
	await expect(reader.getByRole('navigation', { name: 'Breadcrumbs' })).toHaveCount(0);

	// About moved to /company/ in its sidebar takes Team along, leaving redirects.
	await row('About').click();
	const address = page.getByRole('textbox', { name: 'Address' });
	await address.fill('/company/');
	await address.press('Enter');
	await expect.poll(async () => (await site()).redirects).toEqual({ '/about/': '/company/', '/about/team/': '/company/team/' });
	expect((await site()).pages.map((p) => p.address)).toContain('/company/team/');
	await expect(row('Team')).toContainText('/company/team/');

	// The links follow: Team's breadcrumbs and Home's menu go to /company/.
	await page.screenshot({ path: '.scratch/e139/moved-list.png' });
	await expect.poll(async () => {
		await reader.goto('http://site.test/company/team/');
		return reader.getByRole('navigation', { name: 'Breadcrumbs' }).getByRole('link', { name: 'About' }).getAttribute('href');
	}).toBe('../../company/');
	await reader.screenshot({ path: '.scratch/e139/moved.png' });
	await expect.poll(async () => {
		await reader.goto('http://site.test/');
		return reader.locator('.ll-root').first().getByRole('link', { name: 'About' }).getAttribute('href');
	}).toBe('./company/');
	// The old address sends a reader on.
	await reader.goto('http://site.test/about/team/');
	await expect(reader).toHaveURL('http://site.test/company/team/');
});

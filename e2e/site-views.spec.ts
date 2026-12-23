/* The Sites editor's views (E125, docs/editors/sites/the-editor.md#views): Pages, Posts, Templates
   and Settings in the toolbar; a Page made in the Sites editor is a Draft of its site until it's
   published, then listed under Pages; a setting changed in Settings; and a post published at the
   site's own post address, drawn by the engine's headless Chromium. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; key: string; posts: string; post_address: string; name: string; drafts: { layout: string; address: string }[]; pages: { address: string; layout: string; post: string }[] };

async function openSites(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area).toBeVisible();
	return area;
}

test('the views: a Page made as a draft and published, a setting changed, a post at the site’s address (E125)', async ({ page }) => {
	const post = (await (await page.request.post('/api/layouts', {
		data: { type: 'web_template', name: 'Post', parameters: [{ id: 'title', name: 'Title', type: 'string' }], components: [{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'title' } } }] }
	})).json()) as { key: string };
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment', template: post.key } })).json()) as Site;
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;

	const area = await openSites(page);
	const views = page.getByRole('tablist', { name: 'Views' });
	const header = page.getByRole('toolbar', { name: 'Sites header' });
	await expect(views.getByRole('tab', { name: /^Pages/ })).toHaveAttribute('aria-selected', 'true');

	// New Page makes a Page of the site, a draft at its home, as it's the first, and opens it in
	// the Layout Editor; Back returns.
	await header.getByRole('button', { name: 'New Page', exact: true }).click();
	const layoutHeader = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await expect(layoutHeader).toBeVisible();
	await expect.poll(async () => (await got()).drafts.map((d) => d.address)).toEqual(['/']);
	await layoutHeader.getByRole('button', { name: 'Back', exact: true }).click();
	const draft = area.getByRole('option').filter({ hasText: 'Draft' });
	await expect(draft).toContainText('Draft');

	// Published from its sidebar, it's a page of the site, under Pages.
	await draft.click();
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('button', { name: 'Publish', exact: true }).click();
	await expect.poll(async () => (await got()).pages.map((p) => p.address)).toEqual(['/']);
	expect((await got()).drafts).toEqual([]);
	await expect(area.locator('[data-key="/"]')).toContainText('Published');

	// Templates lists the site's Post Template.
	await views.getByRole('tab', { name: /^Templates/ }).click();
	await expect(area.locator(`[data-key="${post.key}"]`)).toContainText('Post Template');

	// Settings: the site's fields as a page, the sidebar put away; a change sent as it settles,
	// and one refused put back, the header still saved.
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar).toBeVisible();
	await views.getByRole('tab', { name: /^Settings/ }).click();
	await expect(sidebar).toHaveCount(0);
	await area.getByRole('tablist', { name: 'Site Settings tabs' }).getByRole('tab', { name: 'Posts' }).click();
	const address = area.getByRole('textbox', { name: 'Post Address' });
	await address.fill('/news/');
	await address.press('Enter');
	await expect(page.getByText(/A post.s address needs \{slug\}/).first()).toBeVisible();
	await expect(area.getByRole('textbox', { name: 'Post Address' })).toHaveValue('/{year}/{slug}/');
	await expect(header.getByText('Not saved')).toHaveCount(0);
	await address.fill('/news/{slug}/');
	await address.press('Enter');
	await expect.poll(async () => (await got()).post_address).toBe('/news/{slug}/');

	// A post, published at the site's address; the sidebar's back.
	await views.getByRole('tab', { name: /^Posts/ }).click();
	await expect(sidebar).toBeVisible();
	await header.getByRole('button', { name: 'New Post', exact: true }).click();
	const title = page.getByRole('textbox', { name: 'Title', exact: true }).first();
	await title.fill('Beans');
	const records = async () => ((await (await page.request.post('/api/database/list', { data: { table: site.posts } })).json()) as { records: { title: string }[] }).records;
	await expect.poll(async () => (await records())[0]?.title).toBe('Beans');
	await area.getByRole('button', { name: 'Publish', exact: true }).click();
	await expect.poll(async () => (await got()).pages.filter((p) => p.post).map((p) => p.address)).toEqual(['/news/beans/']);
});

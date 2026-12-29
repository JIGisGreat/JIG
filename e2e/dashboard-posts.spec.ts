/* A dashboard listing a site's posts (docs/library/sites/building-a-site.md#posts-lists): a widget's
   Link List whose Source is Posts, its Site bound to the widget's parameter and its Status All,
   lists the site's published posts and its drafts; a List with no site says to choose one; and a
   draft clicked opens in the Sites editor, to be written. */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('a dashboard widget lists a site’s posts and drafts, and an item opens its post', async ({ page }) => {
	await openLayout(page);
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string; id: string; posts: string };
	};
	const template = await post('/api/layouts', { type: 'web_template', name: 'Post Look' });
	const site = await post('/api/sites', { name: 'Kitchen Blog', template: template.key });
	const published = await post('/api/database/records', { table: site.posts, data: { title: 'Published Post', date: { $datetime: '2026-01-01T00:00:00Z' } } });
	const done = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: published.id } });
	expect(done.ok(), await done.text()).toBe(true);
	await post('/api/database/records', { table: site.posts, data: { title: 'Draft Post', date: { $datetime: '2026-02-01T00:00:00Z' } } });

	const lists = await post('/api/layouts', {
		name: 'Site Posts',
		parameters: [{ id: 'site', name: 'Site', type: 'string', default: '' }],
		components: [
			{ id: 'all', type: 'linklist', parent: null, props: { source: s('posts'), posts_site: { kind: 'param', param: 'site' }, posts_status: s('all') }, on: {} },
			{ id: 'none', type: 'list', parent: null, props: { source: s('posts') }, on: {} }
		]
	});
	await post('/api/dashboards', {
		name: 'Writing Desk',
		placements: [{ id: 'posts', source: lists.key, x: 0, y: 0, w: 6, h: 6, values: { site: 'Kitchen Blog' } }]
	});

	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).first().click();
	await page.getByRole('menuitem', { name: 'Writing Desk', exact: true }).click();

	// The site's posts, the draft first as the newest; the list with no site asks for one.
	const all = page.locator('[data-wc="all"]');
	await expect(all.getByRole('button')).toHaveText(['Draft Post', 'Published Post']);
	await expect(page.locator('[data-wc="none"]')).toContainText('Choose a site to list its posts');

	// The draft opens in the Sites editor, to be written.
	await all.getByRole('button', { name: 'Draft Post' }).click();
	await expect(page.getByPlaceholder('Title')).toHaveValue('Draft Post');
});

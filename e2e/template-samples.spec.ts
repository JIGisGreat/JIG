/* Samples in a web template (docs/editors/layout-editor/web-pages.md#samples-while-its-built): a
   Title and a Date added bound to their parameters, empty, show Post Title and a date on the Layout
   Editor's canvas, in their own style; a post published in that template shows only what it's
   given, never a sample. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const param = (param: string) => ({ kind: 'param', param });
const given = (id: string, name: string, type = 'string') => ({ id, name, type, default: type === 'list' ? [] : '', description: '' });

async function layoutEditor(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	return page.getByRole('toolbar', { name: 'Layout Editor header' });
}

test('a Title and a Date added to a post template show samples on the canvas', async ({ page }) => {
	expect((await page.request.post('/api/layouts', { data: { type: 'web_template', name: 'Post Template' } })).ok()).toBe(true);
	await layoutEditor(page);
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Post Template', exact: true }).click();
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	await page.getByRole('button', { name: 'Add a component bound to Title', exact: true }).click();
	await page.getByRole('button', { name: 'Add a component bound to Date', exact: true }).click();

	const texts = page.locator('.wn--text');
	await expect(texts.filter({ hasText: 'Post Title' })).toBeVisible();
	await expect(texts.filter({ hasText: '2026-02-01' })).toBeVisible();
});

test('a post published in a template with empty values shows no samples', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'web_template',
			name: 'Post Template',
			parameters: [given('title', 'Title'), given('date', 'Date'), given('summary', 'Summary'), given('tags', 'Tags', 'list'), given('author', 'Author')],
			components: [
				{ id: 't', type: 'text', props: { text: param('title') } },
				{ id: 'd', type: 'text', props: { text: param('date') } },
				{ id: 's', type: 'text', props: { text: param('summary') } },
				{ id: 'g', type: 'taggroup', props: { items: param('tags') } },
				{ id: 'a', type: 'text', props: { text: param('author') } }
			]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const template = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment', template } })).json()) as { id: string; folder: string; posts: string };
	const record = await page.request.post('/api/database/records', { data: { table: site.posts, data: { title: 'Beans' } } });
	expect(record.ok(), await record.text()).toBe(true);
	const id = ((await record.json()) as { id: string }).id;
	const done = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: id } });
	expect(done.ok(), await done.text()).toBe(true);
	const at = ((await done.json()) as { address: string }).address;
	const html = await (await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}${at}index.html`)}`)).text();
	expect(html).toContain('Beans');
	for (const sample of ['Post Title', 'sums up the post', 'Another Tag', '2026-02-01', 'Author']) expect(html).not.toContain(sample);
});

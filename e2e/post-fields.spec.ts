/* A post's own fields (docs/library/sites/posts.md#what-spans-pages): what its lists show of them
   on a page published for real, a picture as its copy in the site, and their fields in the Sites
   editor's sidebar (docs/editors/sites/list-and-sidebar.md#the-templates-fields). */

import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';

// One pixel.
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==', 'base64');

test('a list shows a post’s picture as its published copy, and the sidebar edits its fields', async ({ page }) => {
	const folder = mkdtempSync(join(tmpdir(), 'jig-private-'));
	try {
		const picture = join(folder, 'holiday.png');
		writeFileSync(picture, PNG);
		const post = async (url: string, data: unknown) => {
			const res = await page.request.post(url, { data: data as object });
			expect(res.ok(), await res.text()).toBe(true);
			return res.json();
		};
		const value = (v: unknown) => ({ kind: 'static', value: v });
		const template = await post('/api/layouts', {
			type: 'web_template', name: 'Recipe',
			parameters: [
				{ id: 'hero', name: 'Hero Image', type: 'string' },
				{ id: 'price', name: 'Price ($)', type: 'float' },
				{ id: 'extra', name: 'Extra', type: 'json' },
				{ id: 'cooked', name: 'Cooked On', type: 'datetime' }
			],
			components: [{ id: 'h', type: 'image', props: { src: { kind: 'param', param: 'hero' } } }]
		});
		const home = await post('/api/layouts', {
			type: 'page', name: 'Home',
			parameters: [{ id: 'latest', name: 'Latest', type: 'list' }],
			components: [
				{ id: 'l', type: 'list', props: { source: value('posts') } },
				{ id: 'r', type: 'repeat', props: { source: value('posts') } },
				{ id: 'i', type: 'image', parent: 'r', props: { src: { kind: 'item', field: 'Hero Image' }, alt: value('Repeated') } },
				{ id: 't', type: 'table', props: { rows: { kind: 'param', param: 'latest' } } }
			]
		});
		const site = await post('/api/sites', { name: 'Kitchen', template: template.key });
		const { id: rid } = await post('/api/database/records', { table: site.posts, data: { title: 'Soup', hero_image: picture, price: 12.5, old_note: 'Left over' } });
		await post(`/api/sites/${site.id}/posts/publish`, { post: rid });
		const done = await post(`/api/sites/${site.id}/pages`, { layout: home.key, address: '/' });
		const root = dirname(done.path);
		const html = () => readFileSync(done.path, 'utf8');
		await expect.poll(html).toContain('Soup');
		expect(html()).not.toContain('holiday');
		expect(html()).not.toContain(folder);

		// The page as a reader has it: the post's title a link, its picture the site's copy.
		await page.route('http://site.test/**', async (route) => {
			const path = new URL(route.request().url()).pathname;
			await route.fulfill({ path: join(root, path.endsWith('/') ? `${path}index.html` : path) });
		});
		await page.goto('http://site.test/');
		await expect(page.locator('li').getByRole('link', { name: 'Soup' })).toBeVisible();
		await expect.poll(() => page.getByAltText('Repeated').evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);
		await expect(page.getByRole('cell', { name: /^\.\/assets\/[0-9a-f]{16}\.png$/ })).toBeVisible();

		await openLayout(page);
		await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
		await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
		const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
		await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Posts/ }).click();
		await area.getByRole('option').filter({ hasText: 'Soup' }).click();
		const panel = page.getByRole('group', { name: 'Page', exact: true });
		await expect(panel.getByText('Recipe', { exact: true })).toBeVisible();
		await expect(panel.getByText('Not in the template')).toBeVisible();
		await expect(panel.getByText('Left over')).toBeVisible();
		await expect(panel.getByRole('button', { name: /Choose Cooked On/ }).first()).toBeVisible();
		const record = async () => ((await (await page.request.get(`/api/database/record?id=${encodeURIComponent(rid)}`)).json()) as Record<string, unknown>);

		// A number emptied is off the record, and shows empty.
		const price = panel.getByRole('slider', { name: 'Price ($)' });
		await expect(price).toContainText('12.500');
		await price.click();
		await panel.getByRole('textbox', { name: 'Price ($)' }).fill('');
		await page.keyboard.press('Enter');
		await expect.poll(async () => 'price' in (await record())).toBe(false);
		await expect(price).not.toContainText(/\d/);

		// JSON is saved once it parses, and marked until it does.
		const extra = panel.getByRole('textbox', { name: 'Extra' });
		await extra.fill('{"a": ');
		await expect(extra).toHaveAttribute('aria-invalid', 'true');
		await expect(panel.getByText('Not JSON yet, so it isn’t saved')).toBeVisible();
		await extra.fill('{"a": 1}');
		await expect(extra).toHaveAttribute('aria-invalid', 'false');
		await expect.poll(async () => (await record()).extra).toEqual({ a: 1 });
	} finally {
		rmSync(folder, { recursive: true, force: true });
	}
});

/* A post's own fields (docs/library/sites/posts.md#what-spans-pages): what its lists show of them
   on a page published for real, a picture as its copy in the site, and their fields in the Sites
   editor's sidebar (docs/editors/sites/list-and-sidebar.md#the-templates-fields), renamed with
   the template's parameter (#renaming-a-parameter). */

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

test('renaming a template’s parameter offers to rename its posts’ fields, one undo step', async ({ page }) => {
	const made = async (url: string, data: unknown) => {
		const res = await page.request.post(url, { data: data as object });
		expect(res.ok(), await res.text()).toBe(true);
		return res.json();
	};
	const template = await made('/api/layouts', { type: 'web_template', name: 'Recipe', parameters: [{ id: 'sub', name: 'Subtitle', type: 'string' }] });
	const site = await made('/api/sites', { name: 'Kitchen', template: template.key });
	const { id: soup } = await made('/api/database/records', { table: site.posts, data: { title: 'Soup', subtitle: 'Hot' } });
	const { id: stew } = await made('/api/database/records', { table: site.posts, data: { title: 'Stew', subtitle: 'Old', strapline: 'Mine' } });
	// Matched by name, though not as the sidebar would write it: undo gives it back as it was.
	const { id: pie } = await made('/api/database/records', { table: site.posts, data: { title: 'Pie', Sub_Title: 'Sweet' } });
	const record = async (rid: string) => (await (await page.request.get(`/api/database/record?id=${encodeURIComponent(rid)}`)).json()) as Record<string, unknown>;
	const saved = async () => ((await (await page.request.get(`/api/layouts/${encodeURIComponent(template.key)}`)).json()) as { parameters: { name: string }[] }).parameters[0].name;

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Recipe', exact: true }).click();
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	const unsaved = page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('img', { name: 'Unsaved changes' });
	const rename = async (from: string, to: string) => {
		const name = page.locator('.wp-param').getByRole('textbox', { name: 'Name', exact: true });
		// The parameter's section stays open once opened.
		if (!(await name.isVisible())) await page.locator('.wp').getByText(`${from} (String)`, { exact: true }).click();
		await name.fill(to);
		await name.press('Enter');
	};

	// Asked, it renames the parameter and the field in the posts that keep it by name; the one
	// with a field of the new name already keeps its own.
	await rename('Subtitle', 'Strapline');
	const dialog = page.getByRole('dialog');
	await expect(dialog.getByText('2 posts drawn in “Recipe” keep their values under the field “Subtitle”.', { exact: false })).toBeVisible();
	await expect(dialog.getByText('1 other has a field of the new name already and keeps its own.', { exact: false })).toBeVisible();
	// One the engine refuses renames nothing, and the field shows the old name again.
	const refuse = /\/post-fields\/rename$/;
	await page.route(refuse, (route) => route.fulfill({ status: 409, json: { detail: 'Not now' } }));
	await dialog.getByRole('button', { name: 'Rename in Posts' }).click();
	await expect(page.locator('.wp-param').getByRole('textbox', { name: 'Name', exact: true })).toHaveValue('Subtitle');
	expect(await saved()).toBe('Subtitle');
	await page.unroute(refuse);
	await rename('Subtitle', 'Strapline');
	await dialog.getByRole('button', { name: 'Rename in Posts' }).click();
	await expect.poll(async () => (await record(soup)).strapline).toBe('Hot');
	expect('subtitle' in (await record(soup))).toBe(false);
	expect(await record(pie)).toMatchObject({ strapline: 'Sweet' });
	expect(await record(stew)).toMatchObject({ subtitle: 'Old', strapline: 'Mine' });
	expect(await saved()).toBe('Strapline');
	await expect(page.getByText('Renamed the field in 2 posts. 1 kept its own: it has a field of the new name.')).toBeVisible();
	await expect(unsaved).toHaveCount(0);

	// One undo puts the parameter and the posts back, each field as it was.
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Undo Rename Parameter/ }).click();
	await expect.poll(async () => (await record(soup)).subtitle).toBe('Hot');
	const back = await record(pie);
	expect(back.Sub_Title).toBe('Sweet');
	expect('strapline' in back || 'subtitle' in back).toBe(false);
	expect(await saved()).toBe('Subtitle');

	// Parameter Only leaves the posts as they are, the rename the draft's to save.
	await rename('Subtitle', 'Tagline');
	await dialog.getByRole('button', { name: 'Parameter Only' }).click();
	await expect(unsaved).toHaveCount(1);
	expect(await saved()).toBe('Subtitle');
	expect((await record(soup)).subtitle).toBe('Hot');

	// A draft changed by a rename in this window saves as before; one whose template was saved
	// elsewhere since asks.
	await rename('Tagline', 'Strapline');
	await dialog.getByRole('button', { name: 'Rename in Posts' }).click();
	await expect.poll(async () => (await record(soup)).strapline).toBe('Hot');
	const save = async () => {
		await page.locator('.wp').getByText('Parameters', { exact: false }).first().click();
		await page.keyboard.press('Control+s');
	};
	await rename('Strapline', 'Kicker');
	await dialog.getByRole('button', { name: 'Parameter Only' }).click();
	await save();
	await expect(unsaved).toHaveCount(0);
	expect(await saved()).toBe('Kicker');
	await rename('Kicker', 'Lede');
	await expect(unsaved).toHaveCount(1);
	const changed = await page.request.patch(`/api/layouts/${encodeURIComponent(template.key)}`, { data: { description: 'From elsewhere' } });
	expect(changed.ok()).toBe(true);
	await save();
	await expect(dialog.getByText('“Recipe” changed elsewhere')).toBeVisible();
	await dialog.getByRole('button', { name: 'Reload' }).click();
	await expect(unsaved).toHaveCount(0);
	expect(await saved()).toBe('Kicker');
});

test('a parameter renamed to another’s name is refused, and one no post can take is asked about', async ({ page }) => {
	const made = async (url: string, data: unknown) => {
		const res = await page.request.post(url, { data: data as object });
		expect(res.ok(), await res.text()).toBe(true);
		return res.json();
	};
	const parameters = [{ id: 'sub', name: 'Subtitle', type: 'string' }, { id: 'c', name: 'Cover', type: 'string' }];
	const template = await made('/api/layouts', { type: 'web_template', name: 'Recipe', parameters });
	const site = await made('/api/sites', { name: 'Kitchen', template: template.key });
	await made('/api/database/records', { table: site.posts, data: { title: 'Soup', subtitle: 'Hot' } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Recipe', exact: true }).click();
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	await page.locator('.wp').getByText('Subtitle (String)', { exact: true }).click();
	const name = page.locator('.wp-param').getByRole('textbox', { name: 'Name', exact: true }).first();
	const dialog = page.getByRole('dialog');

	await name.fill('cover');
	await name.press('Enter');
	await expect(page.getByText('“Recipe” has a parameter named “Cover” already')).toBeVisible();
	await expect(name).toHaveValue('Subtitle');
	await expect(dialog).toHaveCount(0);

	await name.fill('Summary');
	await name.press('Enter');
	await expect(dialog.getByText('can’t take the name “Summary”', { exact: false })).toBeVisible();
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(name).toHaveValue('Subtitle');
});

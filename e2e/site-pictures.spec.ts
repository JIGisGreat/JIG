/* Pictures (E126, docs/editors/layout-editor/components/pictures.md#pictures): an Image's Source picked from
   the image resources in the file dialog, shown by the resource's name and kept by its reference,
   and a Page published with a resource as an Image (with its Alt Text, Opacity and Blur) and as a
   Card's background, each a file of the site's own. The site is read back from its folder, as
   the publish page's spec reads it. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

/** A picture kept as a resource, its key: a PNG the page draws. */
async function kept(page: Page, name: string, colour: string): Promise<string> {
	const png = await page.evaluate(async (fill) => {
		const c = document.createElement('canvas');
		c.width = 160;
		c.height = 90;
		const g = c.getContext('2d')!;
		g.fillStyle = fill;
		g.fillRect(0, 0, 160, 90);
		const blob = await new Promise<Blob>((done) => c.toBlob((b) => done(b!), 'image/png'));
		return [...new Uint8Array(await blob.arrayBuffer())];
	}, colour);
	const res = await page.request.post(`/api/resources/images/upload?name=${encodeURIComponent(name)}`, { data: Buffer.from(png), headers: { 'content-type': 'application/octet-stream' } });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

test('an Image picked from the image resources is published with its Alt Text, Opacity and Blur (E126)', async ({ page }) => {
	await openLayout(page);
	const field = await kept(page, 'Field', '#d93');
	const paper = await kept(page, 'Paper', '#eee');
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Home',
			components: [
				{ id: 'hero', type: 'card', props: { background: s('picture'), background_picture: s(paper), padding: s('lg') } },
				{ id: 'pic', type: 'image', parent: 'hero', props: { src: s(''), alt: s('A field at dawn'), opacity: s(60), blur: s(3) } }
			]
		}
	});
	const layout = ((await made.json()) as { key: string }).key;

	// Picked in the Layout Editor from the file dialog's Resources, shown by its name.
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: /Home/ }).click();
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem').filter({ hasText: 'Image' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('button', { name: 'Choose Source' }).click();
	const dialog = page.getByRole('dialog', { name: 'Choose Source' });
	await dialog.getByText('Resources', { exact: true }).click();
	await dialog.getByRole('option').filter({ hasText: 'Field' }).dblclick();
	await expect(sidebar.getByRole('textbox', { name: 'Source' })).toHaveValue('Field');
	await expect(page.locator('.wn-image')).toHaveAttribute('alt', 'A field at dawn');
	// Renamed, it's still the one shown: the layout keeps its reference.
	await page.request.patch(`/api/resources/images/${field.slice('image:'.length)}`, { data: { name: 'Meadow' } });
	await expect(sidebar.getByRole('textbox', { name: 'Source' })).toHaveValue('Meadow');
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).hover();
	await page.keyboard.press('Control+s');
	await expect.poll(async () => JSON.stringify(await (await page.request.get(`/api/layouts/${layout.slice('layout:'.length)}`)).json())).toContain(field);

	// Published: the picture and the background are files in the site, linked relatively.
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Farm' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto('http://site.test/');
	const img = page.getByRole('img', { name: 'A field at dawn' });
	await expect(img).toHaveAttribute('src', /^assets\/[0-9a-f]{16}\.webp$/);
	await expect.poll(() => img.evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth)).toBe(160);
	expect(await img.evaluate((i) => [getComputedStyle(i).opacity, getComputedStyle(i).filter])).toEqual(['0.6', 'blur(3px)']);
	const back = await page.evaluate(() => document.querySelector('[style*="url("]')?.getAttribute('style')?.match(/url\("?([^")]+)/)?.[1]);
	expect(back).toMatch(/^assets\/[0-9a-f]{16}\.webp$/);
	expect(await page.evaluate(async (url) => (await fetch(url)).ok, back!)).toBe(true);
});

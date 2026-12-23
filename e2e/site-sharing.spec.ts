/* Publishing basics (E127, docs/library/sites/publishing-basics.md): a site's Description set in
   Settings and said in its pages' heads, its Icon picked from the image resources, and its
   missing page, the design system's 404 drawn by the engine's headless Chromium in the site's
   theme. The site is read back from its folder, as the publish page's spec reads it. */

import { expect, openLayout, test } from './fixtures.ts';

type Site = { id: string; folder: string; description: string; icon: string; kept: Record<string, string> };

test('a site’s description and icon in its pages’ heads, and its missing page (E127)', async ({ page }) => {
	await openLayout(page);
	const png = await page.evaluate(async () => {
		const c = document.createElement('canvas');
		c.width = c.height = 64;
		const g = c.getContext('2d')!;
		g.fillStyle = '#396';
		g.fillRect(0, 0, 64, 64);
		const blob = await new Promise<Blob>((done) => c.toBlob((b) => done(b!), 'image/png'));
		return [...new Uint8Array(await blob.arrayBuffer())];
	});
	const icon = await page.request.post('/api/resources/images/upload?name=Mark', { data: Buffer.from(png), headers: { 'content-type': 'application/octet-stream' } });
	const mark = ((await icon.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as Site;
	const home = (await (await page.request.post('/api/layouts', { data: { type: 'page', name: 'Home', components: [{ id: 't', type: 'text', props: { text: { kind: 'static', value: 'Hi' } } }] } })).json()) as { key: string };
	const got = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as Site;
	const file = async (path: string) => (await page.request.get(`/api/files/raw?path=${encodeURIComponent(site.folder + path)}`)).text();

	// Settings: the Description typed, the Icon picked from the image resources.
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Settings/ }).click();
	const description = page.getByRole('textbox', { name: 'Description' });
	await description.fill('Beans and more.');
	await description.press('Tab');
	await expect.poll(async () => (await got()).description).toBe('Beans and more.');
	await page.getByRole('tablist', { name: 'Site Settings tabs' }).getByRole('tab', { name: 'Sharing' }).click();
	await page.getByRole('button', { name: 'Choose Icon' }).click();
	const dialog = page.getByRole('dialog', { name: 'Choose Icon' });
	await dialog.getByText('Resources', { exact: true }).click();
	await dialog.getByRole('option').filter({ hasText: 'Mark' }).dblclick();
	await expect.poll(async () => (await got()).icon).toBe(mark);
	await expect(page.getByRole('textbox', { name: 'Icon' })).toHaveValue('Mark');

	// Published: the head says the site's description and icon; a missing address has a page.
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: home.key, address: '/' } });
	expect(done.ok(), await done.text()).toBe(true);
	await expect.poll(async () => (await got()).kept?.icon ?? '').toMatch(/^[0-9a-f]{16}\.png$/);
	const text = await file('/index.html');
	expect(text).toContain('<title>Allotment</title>');
	expect(text).toContain('<meta name="description" content="Beans and more.">');
	expect(text).toMatch(/<link rel="icon" type="image\/png" href="assets\/[0-9a-f]{16}\.png">/);
	await expect.poll(() => file('/404.html'), { timeout: 20_000 }).toContain('Back to Safety');
	const missing = await file('/404.html');
	expect(missing).toContain('<title>Page not found · Allotment</title>');
	expect(missing).toContain('>404<');
});

/* What building a site's look needs (E147, docs/editors/layout-editor/layout.md#background,
   #sticky, components/text.md#text-and-headings,
   components/links.md#links): a container's Background at an Opacity with a Backdrop
   Blur, a page's Fixed picture the window's size on a short page and a long one, a Sticky header,
   a Picture with a Link, a Markdown aligned and in another font, and a Heading, each in the Layout
   Editor's canvas and on the published page. The site is read back from its folder, as the
   publish page's spec reads it. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

/** A picture kept as a resource, its key. */
async function kept(page: Page, name: string, colour: string): Promise<string> {
	const png = await page.evaluate(async (fill) => {
		const c = document.createElement('canvas');
		[c.width, c.height] = [160, 90];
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

/** A layout made through the engine, its key. */
async function made(page: Page, data: unknown): Promise<string> {
	const res = await page.request.post('/api/layouts', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

/** Pages published in a new site, in order, at their addresses, served at http://site.test/. */
async function published(page: Page, pages: [string, string][]): Promise<void> {
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Look' } })).json()) as { id: string; folder: string };
	for (const [layout, address] of pages) {
		const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address } });
		expect(done.ok(), await done.text()).toBe(true);
	}
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

/** The layout named shown in a Layout Editor in the node editor's area. */
async function inEditor(page: Page, name: string): Promise<void> {
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name, exact: true }).click();
}

test('a container’s Background at an Opacity, with a Backdrop Blur, drawn and published (E147)', async ({ page }) => {
	await openLayout(page);
	const key = await made(page, {
		type: 'page', name: 'Frosted',
		components: [
			{ id: 'glass', type: 'column', props: { background: s('surface'), background_opacity: s(40), backdrop_blur: s(8), padding: s('md') } },
			{ id: 't', type: 'text', parent: 'glass', props: { text: s('Over glass') } }
		]
	});
	const look = (el: Element) => [getComputedStyle(el).backgroundColor, getComputedStyle(el).backdropFilter];
	await inEditor(page, 'Frosted');
	const [bg, blur] = await page.locator('[data-wc="glass"]').evaluate(look);
	expect(blur).toBe('blur(8px)');
	expect(bg).toMatch(/(\/ |, )0\.4\)$/);

	await published(page, [[key, '/']]);
	await page.goto('http://site.test/');
	await expect(page.getByText('Over glass')).toBeVisible();
	expect(await page.locator('[data-wc="glass"]').evaluate(look)).toEqual([bg, 'blur(8px)']);
});

test('a Fixed page picture is the window’s size on a short page and a long one, and stays as it scrolls (E147)', async ({ page }) => {
	await openLayout(page);
	const paper = await kept(page, 'Paper', '#36c');
	const surface = { background: s('picture'), background_picture: s(paper), background_attachment: s('fixed'), background_position: s('top') };
	const short = await made(page, { type: 'page', name: 'Short', surface, components: [{ id: 't', type: 'text', props: { text: s('A short page') } }] });
	const long = await made(page, { type: 'page', name: 'Long', surface, components: [{ id: 'tall', type: 'column', props: { height: s('fixed'), fixed_height: s(4000) } }] });

	// In the canvas it's a layer kept in the view, the page's own colour under it.
	await inEditor(page, 'Long');
	await expect(page.locator('.fs-look .bd-picture')).toHaveCount(1);
	expect(await page.locator('.fs-look').evaluate((el) => getComputedStyle(el).backgroundImage)).toBe('none');

	await published(page, [[short, '/'], [long, '/long/']]);
	const window = await page.evaluate(() => innerHeight);
	const picture = () => page.locator('.bd-picture').evaluate((el) => { const r = el.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height)]; });
	await page.goto('http://site.test/');
	await expect(page.getByText('A short page')).toBeVisible();
	expect(await picture()).toEqual([0, window]);
	expect(await page.locator('.bd-picture').evaluate((el) => getComputedStyle(el).backgroundImage)).toMatch(/assets\/[0-9a-f]{16}\.webp/);
	await page.goto('http://site.test/long/');
	expect(await picture()).toEqual([0, window]);
	await page.evaluate(() => scrollTo(0, 2500));
	await expect.poll(() => page.evaluate(() => scrollY)).toBe(2500);
	expect(await picture()).toEqual([0, window]);
});

test('a Sticky header stays at the top of a published page as it scrolls (E147)', async ({ page }) => {
	await openLayout(page);
	const key = await made(page, {
		type: 'page', name: 'Sticky',
		components: [
			{ id: 'bar', type: 'row', props: { position: s('sticky'), sticky_offset: s(4), background: s('surface') } },
			{ id: 'name', type: 'text', parent: 'bar', props: { text: s('The header') } },
			{ id: 'body', type: 'column', props: { height: s('fixed'), fixed_height: s(4000) } },
			{ id: 'end', type: 'text', props: { text: s('The end') } }
		]
	});
	await inEditor(page, 'Sticky');
	expect(await page.locator('[data-root="bar"]').evaluate((el) => [getComputedStyle(el).position, getComputedStyle(el).top])).toEqual(['sticky', '4px']);

	// A web template's header, around a Page's own tall content in its slot, sticks as long.
	const frame = await made(page, {
		type: 'web_template', name: 'Frame',
		components: [
			{ id: 'top', type: 'row', props: { position: s('sticky'), background: s('surface') } },
			{ id: 'brand', type: 'text', parent: 'top', props: { text: s('The site') } },
			{ id: 'slot', type: 'slot', props: { name: s('Content') } }
		]
	});
	const inside = await made(page, { type: 'page', name: 'Inside', template: frame, components: [{ id: 'tall', type: 'column', props: { height: s('fixed'), fixed_height: s(4000) } }, { id: 'end', type: 'text', props: { text: s('Its end') } }] });

	await published(page, [[key, '/'], [inside, '/inside/']]);
	for (const [address, id, end, top] of [['/', 'bar', 'The end', 4], ['/inside/', 'top', 'Its end', 0]] as const) {
		await page.goto(`http://site.test${address}`);
		const bar = page.locator(`[data-wc="${id}"]`);
		await expect(bar).toBeVisible();
		await page.getByText(end).scrollIntoViewIfNeeded();
		await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(3000);
		expect(await bar.evaluate((el) => Math.round(el.getBoundingClientRect().top))).toBe(top);
		await expect(bar).toBeInViewport();
	}
});

test('a Picture with a Link goes to the site’s home page; a script’s link is dropped (E147)', async ({ page }) => {
	await openLayout(page);
	const logo = await kept(page, 'Logo', '#d93');
	const home = await made(page, { type: 'page', name: 'Home', components: [{ id: 't', type: 'text', props: { text: s('Welcome home') } }] });
	const about = await made(page, {
		type: 'page', name: 'About',
		components: [
			{ id: 'logo', type: 'image', props: { src: s(logo), alt: s('Our logo'), link: s(`page:${home}`), max: s(80) } },
			{ id: 'bad', type: 'image', props: { src: s(logo), alt: s('Not a link'), link: s('javascript:alert(1)'), max: s(80) } }
		]
	});
	await published(page, [[home, '/'], [about, '/about/']]);
	await page.goto('http://site.test/about/');
	const link = page.getByRole('link', { name: 'Our logo' });
	await expect(link).toHaveAttribute('href', '../');
	await expect(page.getByRole('link', { name: 'Not a link' })).toHaveCount(0);
	await expect(page.getByRole('img', { name: 'Not a link' })).toBeVisible();
	await link.click();
	await expect(page).toHaveURL('http://site.test/');
	await expect(page.getByText('Welcome home')).toBeVisible();
});

test('a Markdown centred in another font, and a Heading, drawn and published; Add › Display › Heading (E147)', async ({ page }) => {
	await openLayout(page);
	const key = await made(page, {
		type: 'page', name: 'Story',
		components: [
			{ id: 'h', type: 'heading', props: { text: s('Our story'), level: s('2') } },
			{ id: 'md', type: 'markdown', props: { text: s('# Big\n\nIn a quieter font.'), align: s('center'), font: s('mono'), size: s('lg') } },
			{ id: 'plain', type: 'text', props: { text: s('Plain text') } }
		]
	});
	/** The Markdown's alignment, whether its font is the plain Text's, and its heading's size to its body's. */
	const read = () => page.evaluate(() => {
		const md = document.querySelector('[data-wc="md"] .md')!;
		const font = (sel: string) => getComputedStyle(document.querySelector(sel)!).fontFamily;
		const size = (el: Element) => parseFloat(getComputedStyle(el).fontSize);
		return [getComputedStyle(md).textAlign, font('[data-wc="md"] .md') === font('[data-wc="plain"] .wn-text'), Math.round((size(md.querySelector('h1')!) / size(md.querySelector('p')!)) * 10) / 10];
	});
	await inEditor(page, 'Story');
	await expect(page.locator('[data-wc="h"] h2')).toHaveText('Our story');
	expect(await read()).toEqual(['center', false, 1.5]);

	// Text and Heading are Display's own, two steps from Add.
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Display', exact: true }).hover();
	await expect(page.getByRole('menuitem', { name: 'Text', exact: true })).toBeVisible();
	await page.getByRole('menuitem', { name: 'Heading', exact: true }).click();
	await expect(page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /Heading/ })).toHaveCount(2);

	await published(page, [[key, '/']]);
	await page.goto('http://site.test/');
	const heading = page.getByRole('heading', { level: 2, name: 'Our story' });
	await expect(heading).toBeVisible();
	expect(await heading.evaluate((el) => el.tagName)).toBe('H2');
	expect(await read()).toEqual(['center', false, 1.5]);
});

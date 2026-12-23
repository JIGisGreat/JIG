/* Links to a site's pages (E124, docs/library/sites/publishing.md#links-to-the-sites-pages): a
   header's Link List bound to Pages, a Button and a post's Markdown link to the site's pages by
   what they are, and from a post deep in the site each lands on its page in the same tab, the Home
   published before About drawn again once About is; and the Layout Editor's Link List items edited
   as a list, a page picked from the site's. The site is read back from its folder, as the publish
   page's spec reads it. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

async function made(page: Page, data: Record<string, unknown>): Promise<string> {
	const res = await page.request.post('/api/layouts', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

/** The site's folder served at http://site.test/, as the public server would. */
async function served(page: Page, folder: string) {
	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(`${folder}${path.endsWith('/') ? `${path}index.html` : path}`)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
}

test('a header menu, a Button and a post’s Markdown go to the site’s pages from anywhere (E124)', async ({ page }) => {
	const about = await made(page, { type: 'page', name: 'About', components: [{ id: 'who', type: 'text', props: { text: s('We grow beans') } }] });
	const frame = await made(page, {
		type: 'web_template',
		name: 'Frame',
		parameters: [{ id: 'pages', name: 'Pages', type: 'json', default: [] }],
		components: [
			{ id: 'menu', type: 'linklist', props: { items: { kind: 'param', param: 'pages' }, direction: s('across') } },
			{ id: 'go', type: 'button', props: { label: s('Our story'), link: s(`page:${about}`) } },
			{ id: 'join', type: 'button', props: { label: s('Join') } },
			{ id: 'up', type: 'iconbutton', props: { label: s('To the top'), icon: s('lucide:arrow-up'), link: s('#top'), variant: s('solid') } },
			{ id: 'slot', type: 'slot', props: { name: s('Content') } }
		]
	});
	const home = await made(page, { type: 'page', name: 'Home', components: [{ id: 'hi', type: 'text', props: { text: s('Welcome') } }] });
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment', page_template: frame, template: frame, theme: 'theme:jig-classic' } })).json()) as { id: string; folder: string; posts: string };
	const publish = async (layout: string, address: string) => {
		const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address } });
		expect(done.ok(), await done.text()).toBe(true);
		return (await done.json()) as { unlinked: string[] };
	};
	// Home first: About isn't published, so its Button links nowhere, and says so.
	expect((await publish(home, '/')).unlinked).toEqual(['About']);
	await publish(about, '/about/');
	const record = await page.request.post('/api/database/records', { data: { table: site.posts, data: { title: 'Beans', body: 'Back to [home](/) or [about us](page:' + about + ').', address: '/2026/beans/' } } });
	const id = ((await record.json()) as { id: string }).id;
	const posted = await page.request.post(`/api/sites/${site.id}/posts/publish`, { data: { post: id } });
	expect(posted.ok(), await posted.text()).toBe(true);
	await served(page, site.folder);

	// From the post, two folders deep, the menu's About goes to /about/ in the same tab.
	await page.goto('http://site.test/2026/beans/');
	const menu = page.locator('.ll-root');
	await expect(menu).toHaveClass(/ll-across/);
	await expect(menu.getByRole('link', { name: 'Home' })).toHaveAttribute('href', '../../');
	await menu.getByRole('link', { name: 'About' }).click();
	await expect(page).toHaveURL('http://site.test/about/');
	await expect(page.getByText('We grow beans')).toBeVisible();
	expect(page.context().pages()).toHaveLength(1);
	// Its current page marked.
	await expect(page.locator('.ll-root').getByRole('link', { name: 'About' })).toHaveAttribute('aria-current', 'page');

	// A Button's text is its theme's primary button text (JIG Classic's white, not the page's
	// text), with a Link or not, an Icon Button's icon too, and pointed at as well.
	const inks = () => page.evaluate(() => {
		const probe = document.createElement('div');
		probe.style.color = 'var(--colour-button-primary-text)';
		document.querySelector('.pub')!.append(probe);
		const want = getComputedStyle(probe).color;
		probe.remove();
		const ink = (el: Element | null) => (el ? getComputedStyle(el).color : want);
		return { want, got: [...document.querySelectorAll('.pub .btn')].map((b) => [ink(b), ink(b.querySelector('.btn-inner')), ink(b.querySelector('.btn-affix'))]) };
	});
	const before = await inks();
	expect(before.want).toBe('rgb(255, 255, 255)');
	expect(before.got).toEqual([0, 1, 2].map(() => [before.want, before.want, before.want]));
	await page.getByRole('link', { name: 'Our story' }).hover();
	expect((await inks()).got[0]).toEqual([before.want, before.want, before.want]);

	// The Button, a link drawn as a button.
	await page.goto('http://site.test/2026/beans/');
	await page.getByRole('link', { name: 'Our story' }).click();
	await expect(page).toHaveURL('http://site.test/about/');

	// The post's Markdown keeps the site's links.
	await page.goto('http://site.test/2026/beans/');
	await expect(page.getByRole('link', { name: 'about us' })).toHaveAttribute('href', '../../about/');
	await page.getByRole('link', { name: 'home', exact: true }).click();
	await expect(page).toHaveURL('http://site.test/');

	// Home, published before About, was drawn again once About was: its Button now links.
	await expect.poll(async () => {
		await page.goto('http://site.test/');
		return page.getByRole('link', { name: 'Our story' }).count();
	}).toBe(1);
	await expect(page.getByRole('link', { name: 'Our story' })).toHaveAttribute('href', './about/');
});

test('a Link List’s items are edited as a list, a page picked from the site’s (E124)', async ({ page }) => {
	const about = await made(page, { type: 'page', name: 'About' });
	const home = await made(page, { type: 'page', name: 'Home', components: [{ id: 'menu', type: 'linklist', props: { items: s([{ label: 'Docs', link: 'https://example.org/' }]) } }] });
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as { id: string };
	for (const [layout, address] of [[about, '/about/'], [home, '/']]) {
		const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address } });
		expect(done.ok(), await done.text()).toBe(true);
	}

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Home', exact: true }).click();
	await page.locator('[data-wc="menu"]').click();
	const items = page.getByRole('group', { name: 'Items' });
	await expect(items.getByRole('textbox', { name: 'Label' })).toHaveValue('Docs');
	// Added, selected, and its Link picked from the site's pages (E135: a list as a List's).
	await items.getByRole('button', { name: 'Add Item' }).click();
	await expect(items.getByRole('option')).toHaveCount(2);
	await expect(items.getByRole('textbox', { name: 'Label' })).toHaveValue('Item 2');
	await items.getByRole('button', { name: 'Link goes to' }).click();
	await page.getByRole('menuitem', { name: 'A Page of This Site' }).click();
	await items.getByRole('combobox', { name: /^Link/ }).click();
	await page.getByRole('option', { name: /About/ }).click();
	// Moved up, first, and saved.
	await items.getByRole('button', { name: 'Move Up' }).click();
	await expect(items.getByRole('option').first()).toHaveText('Item 2');
	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => {
		const w = (await (await page.request.get(`/api/layouts/${encodeURIComponent(home)}`)).json()) as { components: { id: string; props: { items?: { value?: { link: string }[] } } }[] };
		return w.components.find((c) => c.id === 'menu')?.props.items?.value?.map((i) => i.link);
	}).toEqual([`page:${about}`, 'https://example.org/']);
});

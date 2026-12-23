/* Fixed-size pages in the layout format (docs/editors/layout-editor/pages.md#fixed-size-pages): a
   page a node or the API made is drawn as a page in the Layout Editor (F28c), and keeps its places
   when it's renamed there; only widgets are offered for placing, or placed when dropped (F20e); and
   in a Page, what does nothing once it's published is marked (F34f). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('draws a page made through the API, and keeps its places when it’s renamed (F20e)', async ({ page }) => {
	const box = { x: 40, y: 40, w: 714, h: 80 };
	const made = await page.request.post('/api/layouts', {
		data: { type: 'page', name: 'Flyer', page: { w: 794, h: 1123 }, components: [{ id: 't', type: 'text', props: { text: s('Sale') }, box }] }
	});
	expect(made.ok()).toBe(true);
	const { id } = (await made.json()) as { id: string };
	await page.request.post('/api/layouts', { data: { name: 'Clock' } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Flyer' }).click();
	await expect(page.locator('.pc-page').getByText('Sale')).toBeVisible();
	await expect(page.locator('.we-frame')).toHaveCount(0);

	// Renamed from the header, it keeps its size and its places.
	const field = page.getByRole('textbox', { name: 'Layout name' });
	await field.fill('Poster');
	await field.press('Enter');
	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => ((await (await page.request.get(`/api/layouts/${id}`)).json()) as { name: string }).name).toBe('Poster');
	const got = (await (await page.request.get(`/api/layouts/${id}`)).json()) as { page: unknown; components: { box: unknown }[] };
	expect(got.page).toEqual({ w: 794, h: 1123 });
	expect(got.components[0].box).toEqual(box);

	// A Widget area offers only widgets.
	await page.getByRole('button', { name: 'Editor type: Layout Editor' }).click();
	await page.getByRole('menuitem', { name: 'Widget', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Clock' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Poster' })).toHaveCount(0);

	// Nor is one dragged in from the Resource Manager shown: a warning says only widgets are.
	const carried = await page.evaluateHandle((k) => {
		const dt = new DataTransfer();
		dt.setData('application/x-jig-asset', k);
		return dt;
	}, `layout:${id}`);
	await page.locator('.wvw-main').dispatchEvent('drop', { dataTransfer: carried });
	await expect(page.getByText('“Poster” is a Page: only widgets are placed.').first()).toBeVisible();
	await expect(page.getByText(/isn’t a widget/)).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Clock' })).toBeVisible();
});

test('marks what does nothing once a Page is published (F34f)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page',
			name: 'Shop',
			components: [
				{ id: 'b', type: 'button', props: { label: s('Buy') } },
				{ id: 't', type: 'text', props: { text: s('Hello') } }
			]
		}
	});
	expect(made.ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Shop' }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	await expect(tree.getByRole('img', { name: /Does nothing on a published page/ })).toHaveCount(1);
	await tree.getByRole('treeitem').filter({ hasText: 'Buy' }).click();
	await expect(page.getByText(/Only a Search and the controls in a Form work there/).last()).toBeVisible();
});

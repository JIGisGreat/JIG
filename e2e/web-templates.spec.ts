/* Sites made clear (b82b, docs/library/sites/building-a-site.md#the-model): New Web Template makes
   a template that flows, a Page's unsaved changes are saved as it's published and marked until
   then, and Add puts a component after the one selected inside a container, in that container. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

type Layouts = { layouts: { type: string; name: string; page: unknown }[] };

async function layoutEditor(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	return page.getByRole('toolbar', { name: 'Layout Editor header' });
}

test('New Web Template makes a template that flows, not a slide (b82b)', async ({ page }) => {
	const header = await layoutEditor(page);
	await header.getByRole('button', { name: 'Layout', exact: true }).click();
	await page.getByRole('menuitem', { name: 'New Web Template', exact: true }).click();
	await expect.poll(async () => ((await (await page.request.get('/api/layouts')).json()) as Layouts).layouts.map((l) => [l.type, l.name, l.page]))
		.toContainEqual(['web_template', 'Web Template', null]);
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	await expect(page.getByText('None: a web template flows at the reader’s width, as a site’s pages do.')).toBeVisible();
	await expect(page.getByRole('combobox', { name: /^Theme/ })).toHaveText(/The Site’s/);
});

test('Add puts a component after the one selected, inside its container (b82b)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: { name: 'Header', components: [{ id: 'r', type: 'row' }, { id: 'in', type: 'text', parent: 'r', props: { text: s('Inside') } }, { id: 'out', type: 'text', props: { text: s('After') } }] }
	});
	const header = await layoutEditor(page);
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Header', exact: true }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	const levels = () => tree.getByRole('treeitem').evaluateAll((rows) => rows.map((r) => r.getAttribute('aria-level')));
	await expect.poll(levels).toEqual(['1', '2', '1']);
	await tree.getByRole('treeitem', { name: /Inside/ }).click();
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Display', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'Text', exact: true }).click();
	await expect.poll(levels).toEqual(['1', '2', '2', '1']);
});

test('a Page’s unsaved changes are marked in Sites and saved as it’s published (b82b)', async ({ page }) => {
	const home = (await (await page.request.post('/api/layouts', { data: { type: 'page', name: 'Home', components: [{ id: 't', type: 'text', props: { text: s('Welcome') } }] } })).json()) as { key: string };
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as { id: string };
	expect((await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout: home.key, address: '/' } })).ok()).toBe(true);
	const title = async () => ((await (await page.request.get(`/api/sites/${site.id}`)).json()) as { pages: { title: string }[] }).pages[0].title;

	// Renamed in the Layout Editor, not saved.
	const header = await layoutEditor(page);
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Home', exact: true }).click();
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	const name = page.locator('.wp').getByRole('textbox', { name: 'Name', exact: true });
	await name.fill('Welcome Home');
	await name.press('Enter');
	await expect(header.getByRole('textbox', { name: 'Layout name' })).toHaveValue('Welcome Home');

	// The Sites editor marks it, and publishing it again saves it first.
	await header.getByRole('button', { name: 'Editor type: Layout Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	const row = area.locator('[data-key="/"]');
	await expect(row.getByRole('img', { name: 'Unsaved' })).toBeVisible();
	await page.getByRole('toolbar', { name: 'Sites header' }).getByRole('button', { name: 'Page', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Publish a Page…', exact: true }).click();
	const dialog = page.getByRole('dialog', { name: 'Publish a Page' });
	await expect(dialog.getByText('It has changes the Layout Editor hasn’t saved: they’re saved first.')).toBeVisible();
	await dialog.getByRole('button', { name: 'Publish', exact: true }).click();
	await expect.poll(title).toBe('Welcome Home');
	const saved = ((await (await page.request.get('/api/layouts')).json()) as Layouts).layouts.find((l) => l.type === 'page');
	expect(saved?.name).toBe('Welcome Home');
	await expect(row.getByRole('img', { name: 'Unsaved' })).toHaveCount(0);
});

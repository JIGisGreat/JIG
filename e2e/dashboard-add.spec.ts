/* What a dashboard's Edit mode adds with, and how a placement sits
   (docs/editors/dashboard/dashboards.md#layout): the toolbar's search and folding sections,
   Shift+A's mega menu, a header hidden, a form's results kept past a reload, and a widget whose
   Background is None drawn with no card. */

import { expect, openLayout, test, type Page } from './fixtures.ts';

/** The Layout workspace's top area as a Dashboard editor showing `name`. */
async function showDashboard(page: Page, name: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name, exact: true }).click();
}

const header = (page: Page) => page.getByRole('toolbar', { name: 'Dashboard header' });

async function placements(page: Page, name: string): Promise<{ id: string; source: string; header?: boolean; keep_results?: boolean; area?: { type: string } }[]> {
	const { dashboards } = (await (await page.request.get('/api/dashboards')).json()) as { dashboards: { id: string; name: string }[] };
	const id = dashboards.find((d) => d.name === name)!.id;
	return ((await (await page.request.get(`/api/dashboards/${id}`)).json()) as { placements: never[] }).placements;
}

test('searches the toolbar, and folds its sections as the area keeps them (E101)', async ({ page }) => {
	await page.request.post('/api/dashboards', { data: { name: 'Board' } });
	await showDashboard(page, 'Board');
	await header(page).getByRole('button', { name: 'Edit', exact: true }).click();
	const toolbar = page.getByRole('complementary', { name: 'Workflows, widgets and editors' });
	const entry = (name: string) => toolbar.getByRole('button', { name, exact: true });
	// Widgets first, then the editors by their groups.
	const titles = await toolbar.locator('summary').allTextContents();
	expect(titles[0].trim()).toBe('Widgets');
	expect(titles.map((x) => x.trim())).toContain('Editors › Organize');
	await expect(entry('New Widget')).toBeVisible();

	// The search narrows every section.
	await toolbar.getByRole('searchbox', { name: 'Search' }).fill('tasks');
	await expect(entry('Tasks')).toBeVisible();
	await expect(entry('New Widget')).toHaveCount(0);
	await toolbar.getByRole('searchbox', { name: 'Search' }).fill('');

	// Folded, and still folded after the toolbar is closed and opened again.
	await toolbar.locator('summary', { hasText: 'Editors › Organize' }).click();
	await expect(entry('Tasks')).toHaveCount(0);
	await page.locator('.db-main').click({ position: { x: 600, y: 400 } });
	await page.keyboard.press('t');
	await expect(toolbar).toBeHidden();
	await page.keyboard.press('t');
	await expect(entry('Calendar')).toHaveCount(0);
	await expect(entry('File Browser')).toBeVisible();

	// Clicked, an editor is placed.
	await entry('File Browser').click();
	await expect.poll(async () => (await placements(page, 'Board')).map((p) => p.area?.type)).toEqual(['files']);
});

test('opens Add as a mega menu on Shift+A in Edit mode (E101)', async ({ page }) => {
	await page.request.post('/api/dashboards', { data: { name: 'Board' } });
	await showDashboard(page, 'Board');
	const main = page.locator('.db-main');
	await main.hover();
	// Not outside Edit mode.
	await page.keyboard.press('Shift+A');
	await expect(page.getByRole('menu', { name: 'Add' })).toHaveCount(0);
	await header(page).getByRole('button', { name: 'Edit', exact: true }).click();
	await main.hover({ position: { x: 300, y: 200 } });
	await page.keyboard.press('Shift+A');
	const menu = page.getByRole('menu', { name: 'Add' });
	await expect(menu).toBeVisible();
	await expect(menu.getByRole('tab', { name: 'Widgets' })).toHaveAttribute('aria-selected', 'true');
	await menu.getByRole('tab', { name: 'Editors' }).click();
	await expect(menu.getByRole('group', { name: 'Organize' })).toBeVisible();
	await menu.getByRole('menuitem', { name: /^Tasks\b/ }).first().click();
	await expect(menu).toHaveCount(0);
	await expect.poll(async () => (await placements(page, 'Board')).map((p) => p.area?.type)).toEqual(['tasks']);

	// The header's Add opens the same, on the tab last shown.
	await header(page).getByRole('button', { name: 'Add', exact: true }).click();
	await expect(menu.getByRole('tab', { name: 'Editors' })).toHaveAttribute('aria-selected', 'true');
});

test('hides a placement’s header outside Edit mode, from the Widget tab (E101)', async ({ page }) => {
	await page.request.post('/api/dashboards', {
		data: { name: 'Board', placements: [{ id: 'a', source: 'lib:default-text-basics:root', x: 0, y: 0 }] }
	});
	await showDashboard(page, 'Board');
	const placed = page.getByRole('group', { name: 'Text Basics' });
	await expect(placed.locator('.dg-head')).toHaveCount(1);
	await placed.click({ button: 'right', position: { x: 20, y: 10 } });
	await page.getByRole('menuitem', { name: 'Widget Settings' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.locator('label').filter({ has: page.getByRole('checkbox', { name: 'Show header' }) }).click();
	await expect.poll(async () => (await placements(page, 'Board'))[0].header).toBe(false);
	// Still there in Edit mode, to move it by; gone outside it.
	await expect(placed.locator('.dg-head')).toHaveCount(1);
	await header(page).getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(placed.locator('.dg-head')).toHaveCount(0);
});

test('keeps a form’s results past a reload with Keep results (E152)', async ({ page }) => {
	await page.request.post('/api/dashboards', {
		data: { name: 'Board', placements: [{ id: 'a', source: 'lib:default-text-basics:root', x: 0, y: 0 }] }
	});
	await showDashboard(page, 'Board');
	const placed = page.getByRole('group', { name: 'Text Basics' });
	await placed.click({ button: 'right', position: { x: 20, y: 10 } });
	await page.getByRole('menuitem', { name: 'Widget Settings' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.locator('label').filter({ has: page.getByRole('checkbox', { name: 'Keep results' }) }).click();
	await expect.poll(async () => (await placements(page, 'Board'))[0].keep_results).toBe(true);
	await header(page).getByRole('button', { name: 'Edit', exact: true }).click();
	await placed.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(placed.getByText('JIG JOINS STRINGS')).toBeVisible();
	await expect(placed.getByText(/^From /)).toHaveCount(0);
	// The window shows it again as it was, and the result the engine kept, which nothing has run.
	const runs: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push(r.url());
	});
	await page.reload();
	await expect(page.getByRole('group', { name: 'Text Basics' }).getByText('JIG JOINS STRINGS')).toBeVisible();
	await expect(page.getByRole('group', { name: 'Text Basics' }).getByText(/^From Today /)).toBeVisible();
	expect(runs).toEqual([]);
});

test('draws a widget whose Background is None with no card (E101)', async ({ page }) => {
	const post = async (name: string, surface: unknown) =>
		((await (await page.request.post('/api/layouts', { data: { name, surface, components: [{ id: 't', type: 'text' }] } })).json()) as { key: string }).key;
	const bare = await post('Bare', { background: { kind: 'static', value: 'none' } });
	const card = await post('Carded', {});
	await page.request.post('/api/dashboards', {
		data: {
			name: 'Board',
			placements: [
				{ id: 'a', source: bare, x: 0, y: 0, header: false },
				{ id: 'b', source: card, x: 4, y: 0 }
			]
		}
	});
	await showDashboard(page, 'Board');
	const look = (name: string) =>
		page.getByRole('group', { name }).evaluate((el) => {
			const s = getComputedStyle(el);
			return { background: s.backgroundColor, blur: s.backdropFilter, border: s.borderTopColor };
		});
	await expect.poll(async () => (await look('Bare')).background).toBe('rgba(0, 0, 0, 0)');
	expect((await look('Bare')).blur).toBe('none');
	expect((await look('Bare')).border).toBe('rgba(0, 0, 0, 0)');
	expect((await look('Carded')).background).not.toBe('rgba(0, 0, 0, 0)');
	expect((await look('Carded')).blur).not.toBe('none');
	await expect(page.getByRole('group', { name: 'Bare' }).locator('.dg-head')).toHaveCount(0);
});

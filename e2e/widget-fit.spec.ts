/* A widget's height fits it when it's placed
   (docs/editors/dashboard/placements.md#fitting-a-widget): placing and fitting are one step, Fit
   Height does it again, and the Layout Editor marks what a fixed height cuts off (E54). */

import { expect, openLayout, test, type Page } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
// Twelve lines of large text: far taller than the three rows a widget is placed at first.
const tall = Array.from({ length: 12 }, (_, i) => ({ id: `t${i}`, type: 'text', props: { text: s(`Line ${i}`), size: s('2xl') } }));

type Placed = { id: string; h: number };

async function placements(page: Page): Promise<Placed[]> {
	const { dashboards } = (await (await page.request.get('/api/dashboards')).json()) as { dashboards: { id: string; name: string }[] };
	const d = dashboards.find((x) => x.name === 'Dashboard')!;
	return ((await (await page.request.get(`/api/dashboards/${d.id}`)).json()) as { placements: Placed[] }).placements;
}

test('fits a widget’s height when it’s placed, and again with Fit Height (E54)', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Tall', asset: true, components: tall } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: /^New/ }).first().click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Tall' }).click();

	// Placed at three rows, then given the rows it needs.
	await expect.poll(async () => (await placements(page))[0]?.h ?? 0).toBeGreaterThan(3);
	const fitted = (await placements(page))[0].h;
	const body = page.getByRole('group', { name: 'Tall' }).locator('.dg-body');
	expect(await body.evaluate((el) => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1);

	// Made shorter by hand, Fit Height gives it the rows again.
	const { dashboards } = (await (await page.request.get('/api/dashboards')).json()) as { dashboards: { id: string; name: string }[] };
	const id = dashboards.find((x) => x.name === 'Dashboard')!.id;
	const [p] = await placements(page);
	await page.request.patch(`/api/dashboards/${id}`, { data: { placements: [{ ...p, h: 2 }] } });
	await expect.poll(async () => (await placements(page))[0].h).toBe(2);
	await page.getByRole('group', { name: 'Tall' }).locator('.dg-head').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Fit Height' }).click();
	await expect.poll(async () => (await placements(page))[0].h).toBe(fitted);
});

test('placing and fitting a widget are one undo step (E54)', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Tall', asset: true, components: tall } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: /^New/ }).first().click();
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Tall' }).click();
	await expect.poll(async () => (await placements(page))[0]?.h ?? 0).toBeGreaterThan(3);

	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Undo Add Widget\b/ }).click();
	await expect.poll(async () => (await placements(page)).length).toBe(0);
});

test('marks what a fixed height cuts off, and says its sizes are cells (E54)', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Fixed', fit: false, h: 2, components: tall } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Fixed' }).click();
	await expect(page.getByText('Cut off at 2 rows: scrolls on a dashboard')).toBeVisible();
	await expect(page.getByText('4 columns × 2 rows on a dashboard')).toBeVisible();

	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout' }).click();
	const sidebar = page.locator('.wp');
	await expect(sidebar.getByText(/In the cells of the dashboard it’s placed on/)).toBeVisible();
	await sidebar.getByRole('combobox', { name: 'Height: Rows' }).click();
	await page.getByRole('option', { name: 'Fit' }).click();
	await expect(page.getByText(/Cut off at/)).toHaveCount(0);
	await expect(page.getByText('4 columns × the rows it needs on a dashboard')).toBeVisible();
});

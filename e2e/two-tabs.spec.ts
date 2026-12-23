/* Two tabs, or a tab and an agent, writing the same layout or dashboard (QA-41's review): neither's
   change is dropped, and nothing says one was (docs/editors/window/saving-and-undo.md#saving,
   docs/architecture/operations/how-it-works.md#whole-document-writes). */

import { expect, openLayout, squareIcons, test, type Page } from './fixtures.ts';

const tabs = (page: Page) => page.getByRole('toolbar', { name: 'Top bar' });

type Saved = { active: string; workspaces: { id: string; name: string; home?: boolean }[] };

test('two tabs each keep their own layout changes, without a word', async ({ page, request }) => {
	const saved = async () => (await (await request.get('/api/layout')).json()) as Saved;
	await openLayout(page);
	const other = await page.context().newPage();
	await squareIcons(other);
	await other.goto('/');
	await expect(tabs(other).getByRole('tab', { name: 'Home' })).toBeVisible();
	await page.waitForTimeout(800);
	const before = (await saved()).workspaces.length;

	// This tab adds a workspace; the other, which never saw it, then changes the active one.
	await tabs(page).getByRole('tab', { name: 'Layout', exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Duplicate/ }).click();
	await expect.poll(async () => (await saved()).workspaces.length).toBe(before + 1);
	await tabs(other).getByRole('tab', { name: 'Home' }).click();
	const home = (await saved()).workspaces.find((w) => w.home)!.id;
	await expect.poll(async () => (await saved()).active).toBe(home);
	expect((await saved()).workspaces.length).toBe(before + 1);
	await expect(tabs(other).getByRole('tab')).toHaveCount(before + 1);

	// And back: this tab's next change keeps the other's.
	await tabs(page).getByRole('tab', { name: 'Layout', exact: true }).click();
	const layoutId = (await saved()).workspaces.find((w) => w.name === 'Layout')!.id;
	await expect.poll(async () => (await saved()).active).toBe(layoutId);
	expect((await saved()).workspaces.length).toBe(before + 1);
	for (const p of [page, other]) expect(await p.getByText(/changed elsewhere/).count()).toBe(0);
});

test('the save made as the page is hidden isn’t refused for the tab’s own save still in flight', async ({ page, request }) => {
	await openLayout(page);
	await page.waitForTimeout(1000);
	const ids = (await (await request.get('/api/layout')).json()) as Saved;
	// The next save is written at once, but its answer is held back.
	let first = true;
	await page.route('**/api/layout*', async (route) => {
		if (route.request().method() !== 'PUT' || !first) return route.continue();
		first = false;
		const res = await route.fetch();
		await new Promise((r) => setTimeout(r, 2000));
		await route.fulfill({ response: res });
	});
	await tabs(page).getByRole('tab', { name: 'Home' }).click();
	await page.waitForTimeout(800);
	await tabs(page).getByRole('tab', { name: 'Layout', exact: true }).click();
	// Hidden before its half second: the save waiting goes at once.
	await page.evaluate(() => {
		Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true });
		document.dispatchEvent(new Event('visibilitychange'));
	});
	const layoutId = ids.workspaces.find((w) => w.name === 'Layout')!.id;
	await page.waitForTimeout(2500);
	expect(((await (await request.get('/api/layout')).json()) as Saved).active).toBe(layoutId);
});

/** A dashboard made by the engine with an area widget, shown in the page's node editor area, with
    its sidebar's Dashboard tab open. */
async function showBoard(page: Page, name: string): Promise<{ id: string; field: ReturnType<Page['getByRole']> }> {
	const made = await page.request.post('/api/dashboards', {
		data: { name, placements: [{ id: 'p', source: 'area', x: 0, y: 0, w: 6, h: 4, area: { type: 'info' } }] }
	});
	expect(made.ok(), await made.text()).toBe(true);
	const { id } = (await made.json()) as { id: string };
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).first().click();
	await page.getByRole('menuitem', { name, exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await header.getByRole('button', { name: 'Sidebar' }).click();
	await page.getByRole('tab', { name: 'Dashboard', exact: true }).click();
	return { id, field: page.getByRole('textbox', { name: 'Name', exact: true }) };
}

test('a dashboard read while the tab writes it never puts back an older revision', async ({ page, request }) => {
	const { id, field } = await showBoard(page, 'Board');
	// Each read of it answers as the engine had it when asked, but late: one that lands after
	// the next write would show the revision before it.
	await page.route(`**/api/dashboards/${id}`, async (route) => {
		if (route.request().method() !== 'GET') return route.continue();
		const res = await route.fetch();
		await new Promise((r) => setTimeout(r, 800));
		await route.fulfill({ response: res });
	});
	for (const name of ['One', 'Two', 'Three']) {
		await field.fill(name);
		await field.press('Enter');
		await page.waitForTimeout(name === 'Two' ? 1500 : 100);
	}
	const board = async () => (await (await request.get(`/api/dashboards/${id}`)).json()) as { name: string };
	await expect.poll(async () => (await board()).name).toBe('Three');
	expect(await page.getByText(/dashboard was changed elsewhere/).count()).toBe(0);
});

test('another tab’s area widget save doesn’t refuse this tab’s next change', async ({ page, request }) => {
	const { id, field } = await showBoard(page, 'Shared');
	await page.waitForTimeout(500);
	// Another tab's area widget shows another editor: view state, written to the dashboard.
	const put = await request.put(`/api/dashboards/${id}/placements/p/area`, { data: { type: 'tasks' } });
	expect(put.ok(), await put.text()).toBe(true);
	await page.waitForTimeout(500);
	await field.fill('Renamed');
	await field.press('Enter');
	await expect.poll(async () => ((await (await request.get(`/api/dashboards/${id}`)).json()) as { name: string }).name).toBe('Renamed');
	expect(await page.getByText(/dashboard was changed elsewhere/).count()).toBe(0);
});

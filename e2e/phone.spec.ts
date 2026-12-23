/* A phone's window (docs/editors/window/phone.md): one editor at a time under a tab bar,
   the toolbar and sidebar sliding in one at a time, Preferences' categories opening into their
   pages, and the desktop's layout never changed by any of it. They run in the browser
   suite's phone project (playwright.config.ts). */

import { expect, test } from './fixtures.ts';
import { PHONE } from './phone-size.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const tabBar = (page: Page) => page.getByRole('tablist', { name: 'Places' });
const tab = (page: Page, name: string) => tabBar(page).getByRole('tab', { name, exact: true });

/** What the desktop's window keeps of its workspaces: their areas and the one shown. */
async function desktop(request: APIRequestContext): Promise<string> {
	const saved = await (await request.get('/api/layout')).json();
	return JSON.stringify({ active: saved.active, workspaces: saved.workspaces });
}

test('a phone shows one editor under a tab bar, and anything else asks for a desktop', async ({ page }) => {
	await page.goto('/');
	await expect(tabBar(page)).toBeVisible({ timeout: 20000 });
	for (const name of ['Home', 'Chat', 'Tasks', 'Automations', 'Preferences']) await expect(tab(page, name)).toBeVisible();
	await expect(tab(page, 'Home')).toHaveAttribute('aria-selected', 'true');
	// No top bar, workspaces or status bar, and the phone's own area, not the desktop's Home.
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toHaveCount(0);
	await expect(page.locator('[data-area="phone-home"]')).toBeVisible();
	await expect(page.locator('[data-area="a-home"]')).toHaveCount(0);
	await expect(page.getByRole('toolbar', { name: 'Dashboard header' })).toBeVisible();

	await tab(page, 'Tasks').click();
	await expect(page.getByRole('toolbar', { name: 'Tasks header' })).toBeVisible();
	await tab(page, 'Automations').click();
	await expect(page.getByRole('toolbar', { name: 'Automations header' })).toBeVisible();

	// A tab that has come to an editor a phone doesn't show (a workflow opened from a chat).
	await page.evaluate(() => localStorage.setItem('jig.phone', JSON.stringify({ tab: 'chat', areas: { chat: { kind: 'area', id: 'x', type: 'node', spaces: {} } } })));
	await page.reload();
	await expect(page.getByText('Node Editor needs a desktop')).toBeVisible();
	await page.getByRole('button', { name: 'Go Home' }).click();
	await expect(page.getByRole('toolbar', { name: 'Dashboard header' })).toBeVisible();
	// The tab shown is kept in this browser, a moment after it changes.
	await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem('jig.phone') ?? '{}').tab)).toBe('home');
	await page.reload();
	await expect(tab(page, 'Home')).toHaveAttribute('aria-selected', 'true');
});

test('the toolbar and sidebar slide in over the editor, one at a time, closed by Close or a swipe', async ({ page }) => {
	await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Harbour notes' } });
	await page.goto('/');
	await tab(page, 'Chat').click();
	await page.getByRole('option', { name: /Harbour notes/ }).click();
	const header = page.getByRole('toolbar', { name: 'Chat header' });
	// The list is in the View menu on a phone, the header keeping to what fits.
	await header.getByRole('button', { name: 'Menus' }).click();
	// Its submenu opens in its place, with Back, and without the keys a phone hasn't.
	await page.getByRole('menuitem', { name: 'View' }).click();
	await expect(page.getByRole('menuitem', { name: 'View' })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Chat', exact: true })).toHaveCount(0);
	await page.getByRole('menuitem', { name: 'View' }).click();
	await expect(page.getByRole('menuitem', { name: 'Chat', exact: true })).toBeVisible();
	await page.getByRole('menuitem', { name: 'View' }).click();
	await expect(page.getByRole('menuitem', { name: 'List', exact: true })).toBeVisible();
	await page.getByRole('menuitem', { name: 'List', exact: true }).click();
	const list = page.getByRole('complementary', { name: 'Chats' });
	await expect(list).toBeVisible();
	// The whole width of the screen, above the tab bar.
	const box = (await list.boundingBox())!;
	expect(Math.round(box.width)).toBe(PHONE.width);
	expect(box.y + box.height).toBeLessThanOrEqual((await tabBar(page).boundingBox())!.y + 1);
	await list.getByRole('button', { name: 'Close' }).click();
	await expect(list).toHaveCount(0);

	await header.getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar).toBeVisible();
	// T over it opens the list, which closes the sidebar.
	await sidebar.hover();
	await page.keyboard.press('t');
	await expect(list).toBeVisible();
	await expect(sidebar).toHaveCount(0);

	// A swipe towards the edge it came from closes it.
	await expect.poll(async () => (await list.boundingBox())?.x).toBe(0);
	await page.mouse.move(300, 400);
	await page.mouse.down();
	for (const x of [280, 240, 180, 120, 60]) await page.mouse.move(x, 405);
	await page.mouse.up();
	await expect(list).toHaveCount(0);
});

/** A finger drawn sideways across the screen at `y`, as Chrome takes a touch, scrolling too. */
async function touchSwipe(page: Page, y: number, xs: number[]) {
	const cdp = await page.context().newCDPSession(page);
	const at = (x: number) => [{ x, y }];
	await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(xs[0]) });
	for (const x of xs.slice(1)) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(x) });
	await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
	await cdp.detach();
}

test('a swipe on something in the sidebar that scrolls sideways scrolls it while it can, and on its body closes it (F52 review, E88)', async ({ page }) => {
	await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Harbour notes' } });
	await page.goto('/');
	await tab(page, 'Chat').click();
	await page.getByRole('option', { name: /Harbour notes/ }).click();
	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect.poll(async () => (await sidebar.boundingBox())?.x).toBe(0);
	// Its tabs are a column of icons, named by their tooltips, under a header naming the one shown.
	const tabs = sidebar.getByRole('tablist', { name: 'Sidebar tabs' });
	await expect(tabs).toHaveAttribute('aria-orientation', 'vertical');
	await tabs.getByRole('tab', { name: 'Editor Settings' }).click();
	await expect(sidebar.getByRole('tabpanel', { name: 'Editor Settings' })).toBeVisible();
	await tabs.getByRole('tab', { name: 'Chat' }).click();

	// Something wide in it, scrolling sideways, as a wide table would.
	await sidebar.getByRole('tabpanel').evaluate((el) => {
		const wide = document.createElement('div');
		wide.className = 'wide';
		wide.style.cssText = 'overflow-x: auto; height: 3rem; flex-shrink: 0';
		wide.innerHTML = '<div style="width: 1200px; height: 100%"></div>';
		el.prepend(wide);
	});
	const strip = sidebar.locator('.wide');
	const scroll = () => strip.evaluate((el) => el.scrollLeft);
	expect(await strip.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeGreaterThan(40);

	// Towards the end, then back towards the edge the sidebar came from: both scroll it, and the
	// sidebar never follows the finger.
	await sidebar.evaluate((el) => {
		const seen = ((window as unknown as { moved: string[] }).moved = [] as string[]);
		new MutationObserver(() => el.style.translate && seen.push(el.style.translate)).observe(el, { attributeFilter: ['style'] });
	});
	const moved = () => page.evaluate(() => (window as unknown as { moved: string[] }).moved);
	// From the strip's start, right of the tabs' column, where a swipe starting on it would close.
	const box = (await strip.boundingBox())!;
	const y = box.y + 10, x = box.x + 20;
	await touchSwipe(page, y, [x + 190, x + 170, x + 140, x + 100, x + 60, x + 20, x]);
	await expect.poll(scroll).toBeGreaterThan(20);
	const scrolled = await scroll();
	await touchSwipe(page, y, [x, x + 20, x + 50, x + 90, x + 130, x + 170, x + 210]);
	await expect.poll(scroll).toBeLessThan(scrolled);
	await expect(sidebar).toBeVisible();
	expect(await moved()).toEqual([]);

	// On its body, the same swipe closes it.
	await touchSwipe(page, 500, [x, x + 20, x + 50, x + 90, x + 130, x + 170, x + 210]);
	await expect(sidebar).toHaveCount(0);
});

test('a menu on a phone leaves out its items’ keys and keeps their other hints (F52 review)', async ({ page }) => {
	await page.request.post('/api/chats', { data: { agent: 'assistant', title: 'Harbour notes' } });
	await page.goto('/');
	await tab(page, 'Chat').click();
	await page.getByRole('option', { name: /Harbour notes/ }).click();
	const header = page.getByRole('toolbar', { name: 'Chat header' });
	await header.getByRole('button', { name: 'Menus' }).click();
	// Undo and Redo, which have keys on a desktop, and View's List and Sidebar, without them.
	await expect(page.getByRole('menuitem', { name: /^Undo/ })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: /^Undo/ }).locator('.pm-hint')).toHaveCount(0);
	await page.getByRole('menuitem', { name: 'View' }).click();
	await expect(page.getByRole('menuitem', { name: 'List', exact: true })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'List', exact: true }).locator('.pm-hint')).toHaveCount(0);
	await expect(page.getByRole('menuitem', { name: 'Sidebar', exact: true }).locator('.pm-hint')).toHaveCount(0);
	await page.keyboard.press('Escape');
	// The composer's agents keep their hint, the model each answers with.
	await page.locator('.ce-agent').click();
	const agent = page.getByRole('menuitem', { name: /^Assistant/ });
	await expect(agent.locator('.pm-hint')).toBeVisible();
	await expect(agent.locator('.pm-hint')).not.toHaveText('');
});

test('Preferences on a phone: the categories open into their pages, with Back', async ({ page }) => {
	await page.goto('/');
	await tab(page, 'Preferences').click();
	const header = page.getByRole('toolbar', { name: 'Preferences header' });
	const categories = page.getByRole('tablist', { name: 'Preferences' });
	await expect(categories).toBeVisible();
	await categories.getByRole('tab', { name: 'Themes' }).click();
	await expect(categories).toHaveCount(0);
	await expect(header.getByText('Themes')).toBeVisible();
	await header.getByRole('button', { name: 'Back' }).click();
	await expect(categories).toBeVisible();
});

test('a phone never changes the desktop’s layout', async ({ page, request }) => {
	await page.setViewportSize({ width: 1400, height: 850 });
	await page.goto('/');
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toBeVisible();
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('textbox', { name: 'Workflow name' })).toBeVisible();
	// The desktop's own saves after switching land first, until the layout holds still.
	await expect.poll(async () => JSON.parse(await desktop(request)).active).toBe('ws-layout');
	let before = '';
	await expect.poll(async () => {
		const was = before;
		before = await desktop(request);
		return was === before;
	}, { intervals: [1500] }).toBe(true);

	// Narrowed to a phone's width, the window is a phone's: used without touching the layout.
	await page.setViewportSize(PHONE);
	await expect(tabBar(page)).toBeVisible();
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Sidebar' }).click();
	await tab(page, 'Tasks').click();
	await expect(page.getByRole('complementary', { name: 'Lists' })).toHaveCount(0);
	await page.getByRole('toolbar', { name: 'Tasks header' }).getByRole('button', { name: 'Lists' }).click();
	await expect(page.getByRole('complementary', { name: 'Lists' })).toBeVisible();
	await tab(page, 'Preferences').click();
	await page.getByRole('tablist', { name: 'Preferences' }).getByRole('tab', { name: 'Themes' }).click();
	await page.waitForTimeout(1200);
	expect(await desktop(request)).toBe(before);

	// Wide again, the desktop is as it was.
	await page.setViewportSize({ width: 1400, height: 850 });
	await expect(page.getByRole('tablist', { name: 'Workspaces' })).toBeVisible();
	await expect(page.getByRole('tab', { name: 'Layout' })).toHaveAttribute('aria-selected', 'true');
});

test('a web app manifest lets a phone add JIG to its home screen', async ({ page, request }) => {
	await page.goto('/');
	const href = await page.locator('link[rel="manifest"]').getAttribute('href');
	expect(href).toBeTruthy();
	const manifest = await (await request.get(new URL(href!, page.url()).pathname)).json();
	expect(manifest).toMatchObject({ name: 'JIG', display: 'standalone', start_url: '/' });
	expect(manifest.icons.length).toBeGreaterThan(0);
	expect((await request.get(manifest.icons[0].src)).ok()).toBe(true);
});

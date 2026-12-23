/* A data-block selector's browser as a mega menu (E84,
   docs/editors/window/area-header.md#the-data-block-selector): the Node Editor's tabs, catalogues
   and details, switching by typing, as tall as its tallest tab (E93), and the Layout Editor's short
   list. */

import { expect, openLayout, test } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const header = (page: Page) => page.getByRole('toolbar', { name: 'Node Editor header' }).first();

/** Copies of Text Basics, half of them in a catalogue, so the browser has tabs. */
async function manyWorkflows(request: APIRequestContext): Promise<void> {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const tools = (await (await request.post('/api/catalogues', { data: { path: 'Tools/Text' } })).json()).catalogue.id as string;
	for (let i = 1; i <= 12; i++) {
		const id = `copy-${i}`;
		const data = { ...doc, id, name: `Copy ${String(i).padStart(2, '0')}`, ...(i % 2 ? { catalogue: tools } : {}) };
		expect((await request.put(`/api/workflows/${id}`, { data })).ok()).toBe(true);
	}
}

test('the workflow browser opens on Recent, its tabs grouped by catalogue, and switches by typing (E84)', async ({ page, request }) => {
	await manyWorkflows(request);
	await openLayout(page);
	const browse = header(page).getByRole('button', { name: 'Browse workflows' });
	await expect(browse).toHaveAttribute('aria-expanded', 'false');
	await browse.click();
	const menu = page.getByRole('menu', { name: 'Workflows' });
	await expect(menu).toBeVisible();
	await expect(browse).toHaveAttribute('aria-haspopup', 'menu');
	await expect(browse).toHaveAttribute('aria-expanded', 'true');
	await expect(menu.getByRole('tablist', { name: 'Workflows' })).toBeVisible();
	const tab = (name: string) => menu.getByRole('tab', { name, exact: true });
	for (const name of ['Create', 'Recent', 'All', 'Workflows', 'Behaviours']) await expect(tab(name)).toBeVisible();
	await expect(tab('Recent')).toHaveAttribute('aria-selected', 'true');
	await expect(menu.getByRole('textbox')).toBeFocused();

	// All: a group per catalogue, Unassigned last; the details say what's known.
	await tab('All').click();
	await expect(menu.getByRole('group', { name: 'Tools › Text' })).toBeVisible();
	await expect(menu.getByRole('group', { name: 'Unassigned' })).toBeVisible();
	await menu.getByRole('group', { name: 'Tools › Text' }).getByRole('menuitem', { name: 'Copy 01' }).hover();
	await expect(menu.getByText('Last saved')).toBeVisible();
	await expect(menu.locator('.md-facts')).toContainText('Tools › Text');

	// A kind's tab lists only its own.
	await tab('Behaviours').click();
	await expect(menu.getByRole('menuitem', { name: 'Default Behaviour' })).toBeVisible();
	await expect(menu.getByRole('menuitem', { name: 'Copy 01' })).toHaveCount(0);

	// Create: what can be made, with no right-click of its own.
	await tab('Create').click();
	await menu.getByRole('menuitem', { name: 'New Workflow' }).click({ button: 'right' });
	await expect(page.getByRole('menu', { name: 'New Workflow' })).toHaveCount(0);

	// Typing finds one once, and Enter shows it.
	await menu.getByRole('textbox').fill('Copy 07');
	await expect(menu.getByRole('menuitem', { name: /Copy 07/ })).toHaveCount(1);
	await page.keyboard.press('Enter');
	await expect(menu).toBeHidden();
	await expect(header(page).getByRole('textbox', { name: 'Workflow name' })).toHaveValue('Copy 07');
});

test('a browser of a few in each tab is only as tall as its tallest tab, whichever is shown (E93)', async ({ page, request }) => {
	await manyWorkflows(request);
	await openLayout(page);
	await header(page).getByRole('button', { name: 'Browse workflows' }).click();
	const menu = page.getByRole('menu', { name: 'Workflows' });
	await expect(menu.getByRole('tab', { name: 'Recent', exact: true })).toHaveAttribute('aria-selected', 'true');
	const height = async () => (await menu.boundingBox())!.height;
	const first = await height();
	// Far short of the usual 40rem, and the same on every tab, so it doesn't jump as they're shown.
	expect(first).toBeLessThan(450);
	for (const name of ['All', 'Behaviours', 'Workflows', 'Create']) {
		await menu.getByRole('tab', { name, exact: true }).click();
		await expect(menu.getByRole('tab', { name, exact: true })).toHaveAttribute('aria-selected', 'true');
		expect(Math.abs((await height()) - first)).toBeLessThan(2);
	}
	// Nothing in the tallest is cut off: its columns fit without scrolling.
	await menu.getByRole('tab', { name: 'All', exact: true }).click();
	const main = menu.locator('.mega-main');
	expect(await main.evaluate((el) => el.scrollHeight - el.clientHeight)).toBeLessThan(2);
});

test('an open browser follows its list, an item renamed changing in place (E84)', async ({ page, request }) => {
	await manyWorkflows(request);
	await openLayout(page);
	await header(page).getByRole('button', { name: 'Browse workflows' }).click();
	const menu = page.getByRole('menu', { name: 'Workflows' });
	await menu.getByRole('tab', { name: 'All', exact: true }).click();
	await menu.getByRole('menuitem', { name: 'Copy 03' }).click({ button: 'right' });
	await page.getByRole('menu', { name: 'Copy 03' }).getByRole('menuitem', { name: 'Rename' }).click();
	const field = header(page).getByRole('textbox', { name: 'Workflow name' });
	await expect(field).toHaveValue('Copy 03');
	await expect(field).toBeFocused();
	await page.keyboard.type('Renamed');
	await page.keyboard.press('Enter');

	// Changed elsewhere while it's open: changed in place, the tab kept.
	await header(page).getByRole('button', { name: 'Browse workflows' }).click();
	await menu.getByRole('tab', { name: 'All', exact: true }).click();
	await expect(menu.getByRole('menuitem', { name: 'Copy 05' })).toBeVisible();
	const doc = await (await request.get('/api/workflows/copy-5')).json();
	expect((await request.put('/api/workflows/copy-5', { data: { ...doc, name: 'Copy Five' } })).ok()).toBe(true);
	await expect(menu.getByRole('menuitem', { name: 'Copy Five' })).toBeVisible();
	await expect(menu.getByRole('tab', { name: 'All', exact: true })).toHaveAttribute('aria-selected', 'true');
});

test('a short browser is one list, sized to what it holds (E84)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click();
	await header(page).getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	const bar = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await bar.getByRole('button', { name: 'Browse layouts' }).click();
	const menu = page.getByRole('menu', { name: 'Layouts' });
	await expect(menu.getByRole('group', { name: 'Create' }).getByRole('menuitem', { name: 'New Document Template' })).toBeVisible();
	await expect(menu.locator('.mega-tab')).toHaveCount(0);
	expect((await menu.boundingBox())!.width).toBeLessThan(page.viewportSize()!.width * 0.6);
	await menu.getByRole('menuitem', { name: 'New Layout' }).click();
	await expect(bar.getByRole('textbox', { name: 'Layout name' })).toBeVisible();
});

test('the chats’ browser has Pinned as a tab, and All under Pinned and the days (E84b)', async ({ page, request }) => {
	for (let i = 1; i <= 12; i++) {
		const chat = await (await request.post('/api/chats', { data: { agent: 'assistant', title: `Talk ${String(i).padStart(2, '0')}` } })).json();
		if (i === 3) await request.patch(`/api/chats/${chat.id}`, { data: { pinned: true } });
	}
	await openLayout(page);
	await header(page).getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('button', { name: 'Browse chats' }).click();
	const menu = page.getByRole('menu', { name: 'Chats' });
	const tab = (name: string) => menu.getByRole('tab', { name, exact: true });
	for (const name of ['Create', 'Recent', 'Pinned', 'All']) await expect(tab(name)).toBeVisible();
	await expect(tab('Recent')).toHaveAttribute('aria-selected', 'true');

	await tab('Pinned').click();
	await expect(menu.getByRole('menuitem', { name: /^Talk 03/ })).toBeVisible();
	await expect(menu.getByRole('menuitem', { name: /^Talk 04/ })).toHaveCount(0);
	await tab('All').click();
	await expect(menu.getByRole('group', { name: 'Pinned' })).toBeVisible();
	await expect(menu.getByRole('group', { name: 'Today' })).toBeVisible();

	// Typing finds one once, though it's in several tabs; Enter shows it.
	await menu.getByRole('textbox').fill('Talk 12');
	await expect(menu.getByRole('menuitem', { name: /Talk 12/ })).toHaveCount(1);
	await page.keyboard.press('Enter');
	await expect(page.getByRole('textbox', { name: 'Chat name' })).toHaveValue('Talk 12');
});

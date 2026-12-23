/* The pseudo-language sweep (docs/architecture/i18n/language.md#the-sweep, F6j): with a little of
   everything made, every editor type is shown in the pseudo-language, something in it picked, its
   sidebar's tabs, its menus and right-click menu open, and each dialog those open; anything shown
   outside the brackets that isn't a name it made, the defaults' or the engine's own text was left
   unwrapped (`sweep.ts`). */

import type { Locator, Page } from '@playwright/test';
import { pseudo } from '../src/lib/i18n/translate.ts';
import { expect, openLayout, test } from './fixtures.ts';
import { Sweep } from './sweep.ts';

test.setTimeout(300_000);

/** A little of everything, made through the engine, and the names it has. */
async function makeThings(page: Page): Promise<string[]> {
	const { request } = page;
	const list = await (await request.post('/api/task-lists', { data: { name: 'Garden' } })).json();
	const beds = await (await request.post('/api/tasks', { data: { title: 'Water the plants', notes: 'Every morning' } })).json();
	await request.post('/api/tasks', { data: { title: 'North bed', parent: beds.id } });
	await request.post('/api/tasks', { data: { title: 'Order seeds', list: list.id } });
	await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello {name}' } });
	await request.post('/api/skills', { data: { name: 'Pruning', description: 'Cut back', instructions: 'Cut' } });
	await request.post('/api/agents', { data: { name: 'Helper' } });
	await request.post('/api/chats', { data: { agent: 'assistant', title: 'Asking' } });
	await request.put('/api/files/text', { data: { path: 'docs/plan.md', text: 'Hi\n', overwrite: true } });
	await request.post('/api/automations', { data: { name: 'Morning', enabled: false, triggers: [{ kind: 'startup' }] } });
	await request.post('/api/database/execute', { data: { query: "CREATE notes CONTENT { title: 'Seeds' };" } });
	// An event and a contact, each changed once, so their histories have the engine's words (F6o).
	const at = new Date(Date.now() + 3_600_000);
	const pad = (n: number) => String(n).padStart(2, '0');
	const start = `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}T${pad(at.getHours())}:00`;
	const harvest = await (await request.post('/api/calendar-events', { data: { title: 'Harvest', start } })).json();
	await request.patch(`/api/calendar-events/${harvest.id}`, { data: { location: 'Shed' } });
	// In an address book of its own, so none is made with the default name, Contacts.
	const book = await (await request.post('/api/address-books', { data: { name: 'Friends' } })).json();
	const rosa = await (await request.post('/api/contacts', { data: { name: 'Rosa', address_book: book.id } })).json();
	// The event's time zone, the system's, as the engine names it.
	const { timezone } = await (await request.get('/api/automations')).json();
	await request.patch(`/api/contacts/${rosa.id}`, { data: { title: 'Gardener' } });
	// A site with a draft post, for the Sites editor.
	const site = await (await request.post('/api/sites', { data: { name: 'Allotment' } })).json();
	await request.post('/api/database/records', { data: { table: site.posts, data: { title: 'Planting', body: 'Beans', status: 'draft' } } });
	return [
		'Garden', 'Order seeds', 'Water the plants', 'Every morning', 'North bed', 'Greeting', 'Hello {name}', 'Hello', 'name', 'Pruning',
		'Cut back', 'Helper', 'Asking', 'Morning', 'docs', 'plan.md', 'notes', 'Seeds', 'title', 'id', 'Harvest', 'Shed', 'Rosa', 'Gardener',
		// The task list the engine makes, the events' and contacts' tables the Calendar editor's
		// agenda defines (its birthdays), the messages' table and their counts' the Mail editor's
		// list defines, and the account and token the suite's setup made.
		'Inbox', 'event', 'contact', 'mail', 'mail_count', 'scratch', 'Scratch',
		// The address book, Rosa's initial on her avatar, and the system's time zone.
		'Friends', 'R', timezone,
		// The site, its draft and its tables.
		'Allotment', 'Planting', 'Beans', 'posts', 'submissions'
	];
}

/** The editor types, by their English names. */
const EDITORS = [
	'Node Editor', 'Resource Manager', 'Agents', 'Skills', 'Prompts', 'File Browser', 'Text Editor', 'Spreadsheet', 'Document Viewer', 'Image Viewer', 'Media Player', '3D Viewer', 'Video Sequencer', 'Timeline', 'Docs', 'Terminal', 'Containers',
	'Automations', 'Tasks', 'Task', 'Calendar', 'Event', 'Contacts', 'Contact', 'Mail', 'Database', 'Chat', 'Dashboard', 'Layout Editor', 'Widget', 'Theme Editor', 'Sites', 'Info', 'Preferences'
];

/** What's picked in each editor's list: one of the names made, or the defaults'. */
const PICKED = /\b(Text Basics|Pruning|Greeting|Helper|docs|Morning|Water the plants|notes|Asking|Home|Welcome|Harvest|Rosa|Planting)\b/;

const named = (key: string, values: Record<string, string>) =>
	Object.entries(values).reduce((s, [k, v]) => s.replace(`{${k}}`, v), pseudo(key));

const header = (page: Page, editor: string) =>
	page.getByRole('toolbar', { name: named('{editor} header', { editor: pseudo(editor) }), exact: true }).first();

class Walk {
	constructor(
		readonly page: Page,
		readonly sweep: Sweep
	) {}

	look = (where: string) => this.sweep.look(this.page, where);

	/** Open a menu with `open`, look at it and each submenu, then open it again for each item
	    that asks for more (an ellipsis in its name) and look at what it opens: a dialog, or a
	    menu such as the Node menu's Add…, which opens the Add menu. */
	async menu(open: () => Promise<void>, where: string) {
		const { page } = this;
		await open();
		const menu = page.getByRole('menu').first();
		if (!(await menu.isVisible().catch(() => false))) return;
		await this.look(where);
		const ITEMS = '[role="menuitem"]:not([aria-haspopup])';
		const dialogs = await menu.locator(ITEMS).evaluateAll((items) =>
			items.flatMap((el, i) => {
				const off = (el as HTMLButtonElement).disabled || el.getAttribute('aria-disabled') === 'true';
				return !off && el.textContent?.includes('…') ? [[i, el.textContent.trim()] as const] : [];
			})
		);
		const subs = menu.locator('[role="menuitem"][aria-haspopup="menu"]');
		for (let i = 0; i < (await subs.count()); i++) {
			await subs.nth(i).hover();
			await page.waitForTimeout(150);
			await this.look(`${where} › ${await subs.nth(i).innerText()}`);
		}
		await this.closeMenus();
		for (const [at, item] of dialogs) {
			await open();
			await page.getByRole('menu').first().locator(ITEMS).nth(at).click({ timeout: 5000 });
			await page.waitForTimeout(400);
			await this.look(`${where} › ${item}`);
			await this.closeDialogs();
			await this.closeMenus();
		}
	}

	/** Open a mega menu with `open` and look at each of its tabs that shows something, or at it
	    whole when it has none (an area's Editor Type). */
	async mega(open: () => Promise<void>, where: string) {
		const { page } = this;
		await open();
		const tabs = page.locator('.mega .mega-tab:not(.is-action)');
		await expect(page.locator('.mega')).toBeVisible();
		await this.look(where);
		for (let i = 0; i < (await tabs.count()); i++) {
			await tabs.nth(i).click();
			await page.waitForTimeout(150);
			await this.look(`${where} › ${await tabs.nth(i).innerText()}`);
		}
		await this.closeMenus();
	}

	async closeMenus() {
		const { page } = this;
		for (let i = 0; i < 3 && (await page.getByRole('menu').count()); i++) await page.keyboard.press('Escape');
		await expect(page.getByRole('menu')).toHaveCount(0);
	}

	async closeDialogs() {
		// The command palette is a dialog only while open (E118), though kept on the page.
		const open = this.page.locator('[role="dialog"], [role="alertdialog"]');
		for (let i = 0; i < 4 && (await open.count()); i++) {
			await this.page.keyboard.press('Escape');
			await this.page.waitForTimeout(150);
		}
		await expect(open).toHaveCount(0);
	}

	/** Pick something in the area, a node or an item of its list, then open its right-click menu. */
	async pick(area: Locator, editor: string) {
		// What the header's selector shows: a dashboard, a widget.
		const browse = area.locator('.dbs-browse button').first();
		if (await browse.count()) {
			// A browser that's a mega menu (E84): each of its tabs.
			await browse.click();
			const mega = await this.page.locator('.mega').isVisible().catch(() => false);
			await this.closeMenus();
			if (mega) await this.mega(() => browse.click(), `${editor} › Browser`);
			// Its item's right-click menu first, which the selector adds Rename to.
			await browse.click();
			const item = this.page.getByRole('menuitem').filter({ hasText: PICKED }).first();
			if (await item.count()) {
				await item.click({ button: 'right' });
				await this.page.waitForTimeout(150);
				await this.look(`${editor}, its browser's right-click menu`);
			}
			await this.closeMenus();
			await browse.click();
			const shown = this.page.getByRole('menuitem').filter({ hasText: PICKED }).first();
			if (await shown.count()) await shown.click();
			await this.closeMenus();
			await this.page.waitForTimeout(300);
		}
		const node = area.locator('.svelte-flow__node').first();
		const item = (await node.count())
			? node
			: area.locator('tr, [role="option"], [role="treeitem"], [role="row"], [role="button"]').filter({ hasText: PICKED }).first();
		if (!(await item.count())) return;
		await item.click();
		await this.page.waitForTimeout(200);
		await this.look(`${editor}, picked`);
		// Picking a chat shows it in the area, in place of the list.
		if (!(await item.isVisible())) return;
		await this.menu(() => item.click({ button: 'right' }), `${editor}, its right-click menu`);
	}

	/** Show each tab in the area in turn: its sidebar's, and Preferences' pages, each page's
	    inner tabs too (E82a). */
	async tabs(area: Locator, editor: string) {
		const all = area.locator('[role="tab"]:not(.pp-tabs [role="tab"])');
		for (let i = 0; i < (await all.count()); i++) {
			const tab = all.nth(i);
			if (!(await tab.isVisible()) || (await tab.isDisabled())) continue;
			await tab.click();
			await this.page.waitForTimeout(150);
			const where = `${editor} › ${(await tab.innerText()) || (await tab.getAttribute('aria-label'))}`;
			await this.look(where);
			await this.dialogButtons(area, where);
			const inner = area.locator('.pp-tabs [role="tab"]');
			for (let j = 1; j < (await inner.count()); j++) {
				await inner.nth(j).click();
				await this.page.waitForTimeout(150);
				const at = `${where} › ${await inner.nth(j).innerText()}`;
				await this.look(at);
				await this.dialogButtons(area, at);
			}
		}
	}

	/** Open each dialog a button in the area opens, named with an ellipsis, and look at it. */
	async dialogButtons(area: Locator, where: string) {
		const buttons = area.locator('button:visible:not([disabled])').filter({ hasText: '…' });
		const names = await buttons.allInnerTexts();
		for (let i = 0; i < names.length; i++) {
			await buttons.nth(i).click({ timeout: 5000 });
			await this.page.waitForTimeout(400);
			await this.look(`${where} › ${names[i].trim()}`);
			await this.closeDialogs();
			await this.closeMenus();
		}
	}

	/** Each of a bar's menu buttons. */
	async menus(bar: Locator, where: string) {
		const buttons = bar.locator('.mb > button');
		for (let i = 0; i < (await buttons.count()); i++) {
			const button = buttons.nth(i);
			if (await button.isDisabled()) continue;
			const name = (await button.innerText()) || (await button.getAttribute('aria-label'));
			await this.menu(() => button.click(), `${where} › ${name}`);
		}
	}
}

test('the pseudo-language sweep: nothing shown is left unwrapped, in every editor (F6j)', async ({ page }) => {
	const sweep = new Sweep(await makeThings(page));
	await sweep.prepare(page);
	const walk = new Walk(page, sweep);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Interface', exact: true }).click();
	await page.getByRole('combobox', { name: 'Language' }).click();
	await page.getByRole('option', { name: 'Pseudo-language', exact: true }).click();
	await expect(page.locator('html')).toHaveAttribute('lang', 'qps-ploc');
	// The Language list fades out still in English, as it was when picked from (H79).
	await expect(page.getByRole('listbox', { name: 'Language', exact: true })).toHaveCount(0);

	const bar = page.getByRole('toolbar', { name: pseudo('Top bar'), exact: true });
	await walk.menus(bar, 'Top bar');
	// Its + and an area's editor type open mega menus, which aren't menu buttons.
	await walk.mega(() => bar.getByRole('button', { name: pseudo('Add workspace'), exact: true }).click(), 'Top bar › Add Workspace');
	const type = () => page.locator('.ah').first().locator('.ah-side button').first().click();
	await walk.mega(type, 'Editor Type');

	// The upper area shows each editor type in turn: its header's first button is its type.
	for (const editor of EDITORS) {
		await type();
		await page.getByRole('menuitem', { name: pseudo(editor), exact: true }).click();
		await expect(header(page, editor)).toBeVisible();
		await page.waitForTimeout(300);
		await walk.look(editor);
		const area = header(page, editor).locator('xpath=ancestor::*[@data-area][1]');
		await sweep.refresh(page); // what it made on opening (a Terminal's shell), listed by its browser
		await walk.pick(area, editor);
		const sidebar = header(page, editor).getByRole('button', { name: pseudo('Sidebar'), exact: true });
		if (await sidebar.count()) {
			await sidebar.click();
			await page.waitForTimeout(200);
			await walk.look(`${editor} sidebar`);
		}
		await walk.dialogButtons(area, editor);
		await walk.tabs(area, editor);
		await sweep.refresh(page);
		await walk.menus(header(page, editor), editor);
	}

	// A canvas, which is no editor type: its header and toolbar, its sidebar and its menus.
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: pseudo('Convert to Canvas'), exact: true }).click();
	await expect(header(page, 'Canvas')).toBeVisible();
	await page.waitForTimeout(300);
	await walk.look('Canvas');
	await header(page, 'Canvas').getByRole('button', { name: pseudo('Sidebar'), exact: true }).click();
	await page.waitForTimeout(200);
	await walk.look('Canvas sidebar');
	await walk.menus(header(page, 'Canvas'), 'Canvas');
	expect(sweep.report(), 'text shown outside the brackets').toEqual([]);
});

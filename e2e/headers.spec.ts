/* Every header laid out alike (E91, docs/editors/window/area-header.md): New or Add on the left
   after the menus, the pin beside the data-block selector, and the toolbar's then the sidebar's
   toggle at the right end. */

import type { Locator, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

/** The Layout workspace's node editor made `editor`, and its header. */
async function show(page: Page, editor: string): Promise<Locator> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: editor, exact: true }).click();
	const header = page.getByRole('toolbar', { name: `${editor} header` }).first();
	await expect(header).toBeVisible();
	return header;
}

/** The names of the buttons on a side of the header, in order. */
const names = (side: Locator) => side.getByRole('button').evaluateAll((els) => els.map((e) => e.getAttribute('aria-label') ?? e.textContent?.trim() ?? ''));

// Each editor changed: its toolbar's toggle (none without a toolbar) and what makes something new.
const EDITORS: { editor: string; toolbar?: string; make?: string }[] = [
	{ editor: 'Tasks', toolbar: 'Lists', make: 'New' },
	{ editor: 'Calendar', toolbar: 'Calendars', make: 'New' },
	{ editor: 'Contacts', toolbar: 'Address Books', make: 'New' },
	{ editor: 'Mail', toolbar: 'Folders' },
	{ editor: 'Automations', make: 'New' },
	{ editor: 'Database', toolbar: 'Tables', make: 'New Record' },
	{ editor: 'Image Viewer', toolbar: 'Toolbar' },
	{ editor: 'Video Sequencer', toolbar: 'Toolbar' },
	{ editor: 'Containers', toolbar: 'Toolbar' },
	{ editor: 'File Browser', toolbar: 'Places', make: 'New Folder' },
	{ editor: 'Chat', toolbar: 'List' },
	{ editor: 'Task' },
	{ editor: 'Text Editor' }
];

for (const { editor, toolbar, make } of EDITORS) {
	test(`the ${editor} header: New on the left, the toggles at the right end`, async ({ page }) => {
		const header = await show(page, editor);
		const right = await names(header.locator('.ah-side--right'));
		expect(right.slice(toolbar ? -2 : -1)).toEqual(toolbar ? [toolbar, 'Sidebar'] : ['Sidebar']);
		if (!toolbar) expect(right).not.toContain('Toolbar');
		// Each toggle shows and hides its region.
		const sidebar = header.getByRole('button', { name: 'Sidebar', exact: true });
		const open = await page.getByRole('complementary', { name: 'Sidebar' }).count();
		await sidebar.click();
		await expect(page.getByRole('complementary', { name: 'Sidebar' })).toHaveCount(open ? open - 1 : open + 1);
		if (make) {
			const left = await names(header.locator('.ah-side').first());
			expect(left).toContain(make);
			expect(right).not.toContain(make);
			// The File Browser's before Back, Forward, Up and Refresh.
			if (editor === 'File Browser') expect(left.slice(left.indexOf(make))).toEqual([make, 'Back', 'Forward', 'Parent folder', 'Refresh']);
		}
	});
}

test('the pins sit in the data-block selector', async ({ page }) => {
	const chat = await show(page, 'Chat');
	await expect(chat.getByRole('group', { name: 'Chats' }).getByRole('button', { name: 'Keep this chat here' })).toBeVisible();
	await page.getByRole('button', { name: 'Editor type: Chat' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	const text = page.getByRole('toolbar', { name: 'Text Editor header' }).first();
	await expect(text.getByRole('group', { name: 'Texts' }).getByRole('button', { name: 'Keep this text here' })).toBeDisabled();
});

test('a text kept here stays when a file is opened elsewhere (E91)', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: 'kept.txt', text: 'Opened\n', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Text Editor header' });
	await header.getByRole('button', { name: 'New', exact: true }).click();
	await expect(header.getByRole('textbox', { name: 'Text name' })).toHaveValue('Text');
	const pin = header.getByRole('button', { name: 'Keep this text here' });
	await pin.click();
	// Opened from the File Browser, it goes elsewhere: here the File Browser's area, with Back.
	await page.getByRole('option', { name: /kept\.txt/ }).getByText('kept.txt', { exact: true }).dblclick();
	await expect(header).toHaveCount(2);
	const fields = header.getByRole('textbox', { name: 'Text name' });
	await expect(fields.nth(0)).toHaveValue('kept.txt');
	await expect(fields.nth(1)).toHaveValue('Text');
	await expect(page.locator('.cm-content').first()).toContainText('Opened');
});

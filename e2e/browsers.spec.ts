/* Every editor's data-block selector opens its browser without an error (E86), the Image
   Viewer's, the Media Player's and the 3D Viewer's among them, which have nothing to create; and
   a viewer's with more than a few, in tabs. */

import { expect, openLayout, test } from './fixtures.ts';
import { makePng } from './png-file.ts';

const EDITORS = [
	'Node Editor', 'Layout Editor', 'Widget', 'Dashboard', 'Theme Editor', 'Sites',
	'Chat', 'Agents', 'Skills', 'Prompts',
	'Tasks', 'Task', 'Calendar', 'Event', 'Contacts', 'Contact', 'Mail', 'Automations',
	'Resource Manager', 'File Browser', 'Database', 'Spreadsheet', 'Text Editor', 'Document Viewer',
	'Image Viewer', 'Media Player', 'Video Sequencer', 'Timeline', '3D Viewer',
	'Info', 'Preferences', 'Docs', 'Terminal'
];

test('every editor’s browser opens, and closes again (E86)', async ({ page }) => {
	test.setTimeout(180_000);
	await openLayout(page);
	const opened: string[] = [];
	// The top area's header, whatever it shows (an Info is under it).
	const header = page.getByRole('toolbar', { name: /header$/ }).first();
	for (const editor of EDITORS) {
		if (editor !== 'Node Editor') {
			await header.getByRole('button', { name: /^Editor type:/ }).click();
			await page.getByRole('menuitem', { name: editor, exact: true }).click();
		}
		await expect(header).toHaveAccessibleName(`${editor} header`);
		const browse = header.getByRole('button', { name: /^Browse / });
		if (!(await browse.count())) continue;
		const name = (await browse.first().getAttribute('aria-label'))!.replace(/^Browse /, '');
		await browse.first().click();
		await expect(page.getByRole('menu', { name, exact: true })).toBeVisible();
		await page.keyboard.press('Escape');
		await expect(page.getByRole('menu', { name, exact: true })).toHaveCount(0);
		opened.push(editor);
	}
	// The three viewers among them.
	expect(opened).toEqual(expect.arrayContaining(['Image Viewer', 'Media Player', '3D Viewer']));
});

test('the Image Viewer’s browser with more than a few, in tabs, opens on each (E86)', async ({ page, request }) => {
	for (let i = 1; i <= 12; i++) {
		const png = makePng(4, 4, [i * 20, 80, 40, 255]);
		expect((await request.post(`/api/resources/images/upload?name=Sky%20${i}`, { data: png, headers: { 'content-type': 'image/png' } })).ok()).toBe(true);
	}
	expect((await request.put('/api/files/raw?path=red.png', { data: makePng(8, 8, [255, 0, 0, 255]) })).ok()).toBe(true);
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: /header$/ }).first();
	await header.getByRole('button', { name: /^Editor type:/ }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /red\.png/ }).dblclick();
	await expect(header).toHaveAccessibleName('Image Viewer header');
	await header.getByRole('button', { name: /^Browse / }).click();
	const menu = page.getByRole('menu').filter({ has: page.getByRole('tablist') });
	for (const name of ['Recent', 'All', 'Opened', 'Resources']) {
		await menu.getByRole('tab', { name, exact: true }).click();
		await expect(menu.getByRole('tab', { name, exact: true })).toHaveAttribute('aria-selected', 'true');
	}
	await menu.getByRole('menuitem', { name: 'Sky 12' }).click();
	await expect(menu).toHaveCount(0);
});

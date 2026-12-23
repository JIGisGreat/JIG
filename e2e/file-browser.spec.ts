/* The File Browser (docs/editors/file-browser/README.md). */

import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';

test('fits a long name in the delete dialog (715f)', async ({ page }) => {
	const name = `Idea_${'16baa913f60dec17edfdb1a9bafb9356'.repeat(2)}.md`;
	await page.request.put('/api/files/text', { data: { path: name, text: 'An idea\n', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: new RegExp(name) }).click();
	await page.keyboard.press('Delete');
	const dialog = page.getByRole('dialog');
	await expect(dialog).toContainText(name);
	const box = (await dialog.boundingBox())!;
	const title = (await dialog.getByRole('heading').boundingBox())!;
	expect(title.x).toBeGreaterThanOrEqual(box.x);
	expect(title.x + title.width).toBeLessThanOrEqual(box.x + box.width);
});

test('lists a file another program made, without Refresh (Q29 36ca)', async ({ page }) => {
	const health = await (await page.request.get('/api/health')).json();
	await page.request.put('/api/files/text', { data: { path: 'inbox/a.txt', text: 'a', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'inbox' }).dblclick();
	await expect(page.getByRole('option', { name: /a\.txt/ })).toBeVisible();
	// Written until it's heard: the folder is watched a moment after it's listed.
	await expect(async () => {
		writeFileSync(join(health.paths.files, 'inbox', 'b.txt'), 'b');
		await expect(page.getByRole('option', { name: /b\.txt/ })).toBeVisible({ timeout: 2000 });
	}).toPass();
});

test('Places name the files folder Home and JIG’s own folder App (3531)', async ({ page }) => {
	const health = await (await page.request.get('/api/health')).json();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	const places = page.getByRole('complementary', { name: 'Places' });
	await places.getByRole('button', { name: 'Home', exact: true }).click();
	// Its breadcrumb starts at Home, not the whole path to it (Q-26h).
	const trail = page.getByRole('navigation', { name: 'Folder' });
	await expect(trail.getByText('Home', { exact: true })).toBeVisible();
	await expect(trail).not.toContainText(health.paths.files.split('/').at(-2));
	// The scratch engine keeps everything under one JIG_HOME, its files folder in it.
	await places.getByRole('button', { name: 'App', exact: true }).click();
	await expect(page.getByRole('option', { name: /^files / })).toBeVisible();
	// Places isn't a pop-up: Esc still acts in the editors while it's shown (H84).
	expect(await page.evaluate(async () => (await import('/src/lib/utils/overlay_open.ts')).overlayOpen())).toBe(false);
});

test('List and Thumbnails are buttons in the header, and the list’s headings sort (2e83, 35a1)', async ({ page }) => {
	for (const [name, size] of [['b.txt', 30], ['a.txt', 10], ['c.txt', 20]] as const) {
		await page.request.put('/api/files/text', { data: { path: `sorting/${name}`, text: 'x'.repeat(size), overwrite: true } });
	}
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'sorting' }).dblclick();
	const names = page.locator('[data-column="name"]');
	await expect(names).toHaveText(['a.txt', 'b.txt', 'c.txt']);
	await page.getByRole('button', { name: 'Size', exact: true }).click();
	await expect(names).toHaveText(['a.txt', 'c.txt', 'b.txt']);
	// Again, the other way.
	await page.getByRole('button', { name: 'Size', exact: true }).click();
	await expect(names).toHaveText(['b.txt', 'c.txt', 'a.txt']);
	await page.getByRole('button', { name: 'Name', exact: true }).click();
	await expect(names).toHaveText(['a.txt', 'b.txt', 'c.txt']);

	await page.locator('label[data-tooltip="Thumbnails"]').click();
	await expect(page.locator('.fb-card-name')).toHaveText(['a.txt', 'b.txt', 'c.txt']);
	await expect(page.getByRole('radio', { name: 'Thumbnails' })).toBeChecked();
	await page.locator('label[data-tooltip="List"]').click();
	await expect(names).toHaveCount(3);
});

test('the File Browser’s keys still work after its display toggle is clicked, and a row clicked takes focus (QA-116)', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: 'toggled/a.txt', text: 'a', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'toggled' }).dblclick();
	const row = page.getByRole('listbox', { name: 'Files' }).getByRole('option', { name: /^a\.txt / });
	await row.click();
	await expect(row).toBeFocused();
	// The toggle's radio has focus now: it types nothing, so Delete over the list is the list's.
	await page.locator('label[data-tooltip="Thumbnails"]').click();
	await page.locator('label[data-tooltip="List"]').click();
	await expect(page.getByRole('radio', { name: 'List' })).toBeFocused();
	await row.hover();
	await page.keyboard.press('Delete');
	await expect(page.getByRole('dialog')).toContainText('a.txt');
	await page.keyboard.press('Escape');
});

test('the thumbnails’ size is a slider in the header while they show, 16 to 256 (E20)', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: 'sizes/a.txt', text: 'x', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'sizes' }).dblclick();
	const header = page.getByRole('toolbar', { name: 'File Browser header' });
	const slider = header.getByRole('slider', { name: 'Thumbnail size' });
	await expect(slider).toBeHidden();

	await page.locator('label[data-tooltip="Thumbnails"]').click();
	await expect(slider).toHaveAttribute('aria-valuetext', '128 px');
	const thumb = page.locator('.fb-thumb').first();
	expect((await thumb.boundingBox())!.width).toBeCloseTo(128, 0);
	await slider.fill('4');
	expect(await thumb.evaluate((t) => t.getBoundingClientRect().width)).toBeCloseTo(256, 0);
	// Small: a row, the icon beside the name.
	await slider.fill('0');
	await expect(slider).toHaveAttribute('aria-valuetext', '16 px');
	const [icon, name] = [await thumb.boundingBox(), await page.locator('.fb-card-name').first().boundingBox()];
	expect(icon!.width).toBeCloseTo(16, 0);
	expect(name!.x).toBeGreaterThan(icon!.x + icon!.width);

	await page.locator('label[data-tooltip="List"]').click();
	await expect(slider).toBeHidden();
});

test('the list has a Type column, which sorts, and its columns can be hidden', async ({ page }) => {
	for (const name of ['b.md', 'a.txt', 'c.json']) {
		await page.request.put('/api/files/text', { data: { path: `types/${name}`, text: 'x', overwrite: true } });
	}
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'types' }).dblclick();
	const names = page.locator('[data-column="name"]');
	await expect(page.locator('[data-column="type"]')).toHaveText(['TXT', 'MD', 'JSON']);
	await page.getByRole('button', { name: 'Type', exact: true }).click();
	await expect(names).toHaveText(['c.json', 'b.md', 'a.txt']);

	// A heading's right-click chooses the columns; the name always shows.
	await page.getByRole('button', { name: 'Type', exact: true }).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Name' })).toBeDisabled();
	await page.getByRole('menuitem', { name: 'Type' }).click();
	await expect(page.locator('[data-column="type"]')).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Type', exact: true })).toHaveCount(0);
	await page.getByRole('button', { name: 'Size', exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Show All Columns' }).click();
	await expect(page.locator('[data-column="type"]')).toHaveCount(3);
});

test('the list’s columns resize at their headings’ edges, and fit what they hold (E17)', async ({ page }) => {
	for (const name of ['a.txt', 'b.averyverylongextension']) {
		await page.request.put('/api/files/text', { data: { path: `widths/${name}`, text: 'x', overwrite: true } });
	}
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'widths' }).dblclick();
	const type = page.locator('[data-column="type"]').last();
	const cut = () => type.evaluate((cell) => cell.firstElementChild!.scrollWidth > cell.firstElementChild!.clientWidth);
	await expect.poll(cut).toBe(true);
	const before = (await type.boundingBox())!.width;

	// Type's edge is on its left, since the name takes what's left: dragging it left widens Type.
	const edge = page.getByRole('listbox', { name: 'Files' }).locator('[data-column-edge]').first();
	const at = (await edge.boundingBox())!;
	await page.mouse.move(at.x + at.width / 2, at.y + at.height / 2);
	await page.mouse.down();
	await page.mouse.move(at.x - 30, at.y + at.height / 2, { steps: 4 });
	await page.mouse.move(at.x - 60, at.y + at.height / 2, { steps: 4 });
	await page.mouse.up();
	await expect.poll(async () => Math.round((await type.boundingBox())!.width - before)).toBeGreaterThanOrEqual(55);

	// Kept in the area: drawn again at the same width.
	const dragged = (await type.boundingBox())!.width;
	await page.locator('label[data-tooltip="Thumbnails"]').click();
	await page.locator('label[data-tooltip="List"]').click();
	await expect.poll(async () => Math.round((await type.boundingBox())!.width)).toBe(Math.round(dragged));

	// A double-click fits the column to its longest value.
	await edge.dblclick();
	await expect.poll(cut).toBe(false);
	const fitted = (await type.boundingBox())!.width;

	// Fit Column Widths fits them all, from the Columns menu.
	await edge.hover();
	await page.mouse.down();
	await page.mouse.move(at.x + 200, at.y + at.height / 2, { steps: 4 });
	await page.mouse.up();
	await expect.poll(cut).toBe(true);
	await page.getByRole('button', { name: 'Size', exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Fit Column Widths' }).click();
	await expect.poll(async () => Math.round((await type.boundingBox())!.width)).toBe(Math.round(fitted));
});

test('the Tree display opens folders in place, by their arrows or Right and Left (E19)', async ({ page }) => {
	for (const path of ['tree/notes/a.md', 'tree/notes/old/b.md', 'tree/readme.md']) {
		await page.request.put('/api/files/text', { data: { path, text: 'x', overwrite: true } });
	}
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /^tree / }).dblclick();
	await page.locator('label[data-tooltip="Tree"]').click();
	const list = page.getByRole('listbox', { name: 'Files' });
	const row = (name: string) => list.getByRole('option', { name: new RegExp(`^${name} `) });
	await expect(row('notes')).toHaveAttribute('aria-expanded', 'false');
	await expect(row('a.md')).toBeHidden();

	// The arrow opens a folder, and what's in it sits below it, a level in.
	await row('notes').locator('.fb-twist').click();
	await expect(row('notes')).toHaveAttribute('aria-expanded', 'true');
	await expect(row('a.md')).toHaveAttribute('aria-level', '2');
	const names = await list.getByRole('option').evaluateAll((els) => els.map((e) => e.querySelector('[data-column="name"]')!.textContent!.trim()));
	expect(names).toEqual(['notes', 'old', 'a.md', 'readme.md']);
	const indent = async (name: string) => (await row(name).locator('[data-column="name"]').boundingBox())!.x;
	const name_x = async (name: string) => (await row(name).locator('.fb-name').boundingBox())!.x;
	expect(await name_x('a.md')).toBeGreaterThan(await name_x('notes'));
	expect(await indent('a.md')).toBe(await indent('notes'));

	// Right opens the folder selected, and again goes into it; Left goes back up, then closes it.
	await row('old').click();
	await page.keyboard.press('ArrowRight');
	await expect(row('b.md')).toHaveAttribute('aria-level', '3');
	await page.keyboard.press('ArrowRight');
	await expect(row('b.md')).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('ArrowLeft');
	await expect(row('old')).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('ArrowLeft');
	await expect(row('b.md')).toBeHidden();

	// The search keeps the folders holding a match, and what's open stays open in the area.
	await page.getByRole('searchbox', { name: 'Search this folder' }).fill('a.md');
	await expect(row('notes')).toBeVisible();
	await expect(row('a.md')).toBeVisible();
	await expect(row('readme.md')).toBeHidden();
	await page.getByRole('searchbox', { name: 'Search this folder' }).fill('');
	await page.locator('label[data-tooltip="List"]').click();
	await expect(row('a.md')).toBeHidden();
	await page.locator('label[data-tooltip="Tree"]').click();
	await expect(row('a.md')).toBeVisible();
});

test('the right-click menu compresses, extracts, encrypts and decrypts, asking before it replaces (bb6b, 26f9)', async ({ page }) => {
	for (const path of ['vault/a.txt', 'vault/b.txt']) {
		await page.request.put('/api/files/text', { data: { path, text: path, overwrite: true } });
	}
	for (const name of ['vault.zip', 'vault.tar.age']) await page.request.delete(`/api/files?path=${name}`);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	const row = (name: string) => page.getByRole('listbox', { name: 'Files' }).getByRole('option', { name: new RegExp(`^${name.replace('.', '\\.')} `) });

	// Compress is a submenu of formats; what it makes is selected.
	await row('vault').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Compress' }).hover();
	await page.getByRole('menuitem', { name: 'Zip (.zip)' }).click();
	await expect(row('vault.zip')).toHaveAttribute('aria-selected', 'true');

	// Extracting it beside the folder it holds asks first, saying what replacing does.
	await row('vault.zip').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Extract' }).click();
	const ask = page.getByRole('dialog');
	await expect(ask).toContainText("Extract “vault.zip” over what's there?");
	await expect(ask).toContainText(/vault\/[ab]\.txt is already there, and maybe more\./);
	await page.request.put('/api/files/text', { data: { path: 'vault/a.txt', text: 'changed', overwrite: true } });
	await ask.getByRole('button', { name: 'Replace' }).click();
	await expect(ask).toBeHidden();
	await expect.poll(async () => (await (await page.request.get('/api/files/text?path=vault/a.txt')).json()).text).toBe('vault/a.txt');

	// Encrypt asks for the passphrase twice.
	await row('vault').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Encrypt…' }).click();
	const secret = page.getByRole('dialog', { name: 'Encrypt “vault”' });
	await secret.getByLabel('Passphrase', { exact: true }).fill('correct horse');
	await secret.getByLabel('Again', { exact: true }).fill('correct hose');
	await secret.getByRole('button', { name: 'Encrypt' }).click();
	await expect(secret).toContainText("The passphrases don't match.");
	await secret.getByLabel('Again', { exact: true }).fill('correct horse');
	await secret.getByRole('button', { name: 'Encrypt' }).click();
	await expect(secret).toBeHidden();
	await expect(row('vault.tar.age')).toHaveAttribute('aria-selected', 'true');

	// A wrong passphrase says so in the dialog; the right one gives the folder back.
	await page.request.delete('/api/files?path=vault&contents=true');
	await row('vault.tar.age').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Decrypt…' }).click();
	const open = page.getByRole('dialog', { name: 'Decrypt “vault.tar.age”' });
	await open.getByLabel('Passphrase', { exact: true }).fill('wrong');
	await open.getByLabel('Passphrase', { exact: true }).press('Enter');
	await expect(open).toContainText('The passphrase is wrong');
	await open.getByLabel('Passphrase', { exact: true }).fill('correct horse');
	await open.getByRole('button', { name: 'Decrypt' }).click();
	await expect(open).toBeHidden();
	await expect(row('vault')).toHaveAttribute('aria-selected', 'true');
	const back = await (await page.request.get('/api/files/text?path=vault/b.txt')).json();
	expect(back.text).toBe('vault/b.txt');
});

test('Compress takes several selected into one archive (Q-26d)', async ({ page }) => {
	for (const path of ['several/a.txt', 'several/b.txt']) {
		await page.request.put('/api/files/text', { data: { path, text: path, overwrite: true } });
	}
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /^several / }).dblclick();
	const row = (name: string) => page.getByRole('listbox', { name: 'Files' }).getByRole('option', { name: new RegExp(`^${name.replace('.', '\\.')} `) });
	await row('a.txt').click();
	await row('b.txt').click({ modifiers: ['Control'] });
	await row('b.txt').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Compress 2 Items' }).hover();
	await page.getByRole('menuitem', { name: 'Zip (.zip)' }).click();
	await expect(row('Archive.zip')).toHaveAttribute('aria-selected', 'true');

	// Its label counts what it compresses: the selected rows shown, here one once the search hides the other.
	await row('a.txt').click();
	await row('b.txt').click({ modifiers: ['Control'] });
	await page.getByRole('searchbox', { name: 'Search this folder' }).fill('a.txt');
	await row('a.txt').click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Compress', exact: true })).toBeVisible();
	await page.keyboard.press('Escape');
});

test('a file dropped from the computer over one of the same name asks to replace it', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: 'dropped/a.txt', text: 'old', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /^dropped / }).dblclick();
	await expect(page.getByRole('option', { name: /^a\.txt / })).toBeVisible();

	// A drop from the computer: a.txt is taken, b.txt isn't.
	await page.locator('.fb-main').evaluate((el) => {
		const files = new DataTransfer();
		files.items.add(new File(['new'], 'a.txt'));
		files.items.add(new File(['b'], 'b.txt'));
		for (const type of ['dragover', 'drop']) el.dispatchEvent(new DragEvent(type, { dataTransfer: files, bubbles: true, cancelable: true }));
	});
	await expect(page.getByRole('option', { name: /^b\.txt / })).toBeVisible();
	const dialog = page.getByRole('dialog');
	await expect(dialog).toContainText('Replace “a.txt”?');
	await dialog.getByRole('button', { name: 'Replace' }).click();
	await expect.poll(async () => (await (await page.request.get('/api/files/text?path=dropped/a.txt')).json()).text).toBe('new');
});

test('a box dragged from empty space or a row’s other columns selects what it touches, Shift adding and Ctrl taking away (644c)', async ({ page }) => {
	for (const name of ['a.txt', 'b.txt', 'c.txt', 'd.txt']) {
		await page.request.put('/api/files/text', { data: { path: `boxed/${name}`, text: 'x', overwrite: true } });
	}
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: 'boxed' }).dblclick();
	const row = (name: string) => page.getByRole('option', { name: new RegExp(`^${name.replace('.', '\\.')}`) });
	const selected = page.locator('[role="option"][aria-selected="true"] [data-column="name"]');
	await expect(row('d.txt')).toBeVisible();

	// From below the last row up to the second.
	const last = (await row('d.txt').boundingBox())!;
	const second = (await row('b.txt').boundingBox())!;
	const drag = async (to: { x: number; y: number }, key?: string) => {
		await page.mouse.move(last.x + last.width / 2, last.y + last.height + 30);
		if (key) await page.keyboard.down(key);
		await page.mouse.down();
		await page.mouse.move(to.x, to.y, { steps: 5 });
		await page.mouse.up();
		if (key) await page.keyboard.up(key);
	};
	await drag({ x: second.x + 40, y: second.y + second.height / 2 });
	await expect(selected).toHaveText(['b.txt', 'c.txt', 'd.txt']);
	await expect(page.getByText('3 items selected.')).toBeVisible();

	await drag({ x: last.x + 40, y: last.y + last.height / 2 }, 'Control');
	await expect(selected).toHaveText(['b.txt', 'c.txt']);
	const first = (await row('a.txt').boundingBox())!;
	await drag({ x: first.x + 40, y: first.y + first.height / 2 }, 'Shift');
	await expect(selected).toHaveText(['a.txt', 'b.txt', 'c.txt', 'd.txt']);

	// A row's other columns are empty space for a box too; its name drags it.
	await page.keyboard.press('Alt+a');
	await page.mouse.move(last.x + last.width - 10, last.y + last.height / 2);
	await page.mouse.down();
	await page.mouse.move(second.x + last.width - 60, second.y + second.height / 2, { steps: 5 });
	await page.mouse.up();
	await expect(selected).toHaveText(['b.txt', 'c.txt', 'd.txt']);
});

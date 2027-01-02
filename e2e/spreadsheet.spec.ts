/* The Spreadsheet editor (docs/editors/spreadsheet.md, F27d): a workbook opened through the file
   dialog, its cells drawn as the grid scrolls to them, a formula in the formula bar, the keys,
   the sheets' tabs, and the file read again when it changes. */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';
import { makeXlsx } from './xlsx-file.ts';

const ROWS = 2000;

function book(name = 'Item') {
	const rows: (string | number | [string, number])[][] = [['Id', 'Name', 'Price', 'Double']];
	for (let i = 1; i <= ROWS; i++) rows.push([i, `${name} ${i}`, i * 1.5, [`=C${i + 1}*2`, i * 3]]);
	return makeXlsx({ Prices: rows, Notes: [['Kept here']] });
}

async function upload(page: Page, data: Buffer): Promise<void> {
	const res = await page.request.put('/api/files/raw?path=prices.xlsx&overwrite=true', { data });
	expect(res.ok()).toBeTruthy();
}

async function openBook(page: Page): Promise<void> {
	await upload(page, book());
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Spreadsheet', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).first().click();
	await page.getByRole('dialog', { name: 'Open Spreadsheet' }).getByRole('option', { name: /prices\.xlsx/ }).dblclick();
	await expect(page.getByRole('gridcell', { name: 'Item 1', exact: true })).toBeVisible();
}

const contents = (page: Page) => page.getByRole('textbox', { name: 'Contents' });
const nameBox = (page: Page) => page.getByRole('textbox', { name: 'Name Box' });

test('shows a workbook, its formulas and its sheets (F27d)', async ({ page }) => {
	await openBook(page);
	await page.getByRole('gridcell', { name: '4.5', exact: true }).click();
	await expect(nameBox(page)).toHaveValue('C4');
	await page.keyboard.press('ArrowRight');
	await expect(nameBox(page)).toHaveValue('D4');
	await expect(contents(page)).toHaveValue('=C4*2');

	// To the last row: its tile is read as the grid comes to it.
	await page.keyboard.press('Control+End');
	await expect(nameBox(page)).toHaveValue(`D${ROWS + 1}`);
	await expect(page.getByRole('gridcell', { name: `Item ${ROWS}`, exact: true })).toBeVisible();

	// The Name Box goes to a cell typed.
	await nameBox(page).fill('b1000');
	await nameBox(page).press('Enter');
	await expect(contents(page)).toHaveValue('Item 999');

	await page.getByRole('tab', { name: 'Notes' }).click();
	await expect(page.getByRole('gridcell', { name: 'Kept here' })).toBeVisible();
});

test('makes a new spreadsheet, empty, shown and edited (E99)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Spreadsheet', exact: true }).click();
	await page.getByRole('button', { name: 'New…' }).first().click();
	const dialog = page.getByRole('dialog', { name: 'New Spreadsheet' });
	await dialog.getByRole('textbox', { name: 'File name' }).fill('fresh.xlsx');
	await dialog.getByRole('button', { name: 'Create' }).click();
	await expect(page.getByRole('tab', { name: 'Sheet1' })).toBeVisible();
	await expect(nameBox(page)).toHaveValue('A1');
	await contents(page).fill('hello');
	await contents(page).press('Enter');
	await expect(page.getByRole('gridcell', { name: 'hello', exact: true })).toBeVisible();
});

test('reads the file again when it changes (F27d)', async ({ page }) => {
	await openBook(page);
	await upload(page, book('Thing'));
	await expect(page.getByRole('gridcell', { name: 'Thing 1', exact: true })).toBeVisible();
});

const cell = (page: Page, name: string) => page.getByRole('gridcell', { name, exact: true });

/** The workbook's first sheet as the engine reads it now. */
async function sheetRows(page: Page): Promise<unknown[][]> {
	const res = await page.request.get('/api/spreadsheets/window?path=prices.xlsx&rows=4&columns=6');
	return (await res.json()).cells;
}

test('edits cells, pastes, inserts a row, and undoes each (F27e)', async ({ page }) => {
	await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
	await openBook(page);
	const grid = page.getByRole('grid', { name: 'Cells' });
	await grid.hover();

	// Typing replaces the cell; Enter sets it and goes down. A formula is computed by the engine.
	await cell(page, 'Item 1').click();
	await page.keyboard.type('Pen');
	await page.keyboard.press('Enter');
	await expect(nameBox(page)).toHaveValue('B3');
	await expect(cell(page, 'Pen')).toBeVisible();
	await nameBox(page).fill('e2');
	await nameBox(page).press('Enter');
	await grid.hover();
	await page.keyboard.type('=C2*1000');
	await page.keyboard.press('Enter');
	await expect(cell(page, '1500')).toBeVisible();
	await expect.poll(() => sheetRows(page)).toEqual([
		['Id', 'Name', 'Price', 'Double'],
		[1, 'Pen', 1.5, 3, 1500],
		[2, 'Item 2', 3, 6],
		[3, 'Item 3', 4.5, 9]
	]);

	// Copied and pasted a row down, the formula moves with it: =C3*1000.
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('Control+c');
	await page.keyboard.press('ArrowDown');
	await page.evaluate(() => {
		const dt = new DataTransfer();
		dt.setData('text/plain', '1500');
		document.body.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
	});
	await expect(cell(page, '3000')).toBeVisible();
	await page.keyboard.press('F2');
	await expect(page.getByRole('textbox', { name: 'Cell' })).toHaveValue('=C3*1000');
	await page.keyboard.press('Escape');

	// A row inserted above the first: Ctrl++.
	await grid.hover();
	await page.keyboard.press('Control+Home');
	await page.keyboard.press('Control+Shift+=');
	await expect.poll(async () => (await sheetRows(page))[0]).toEqual([]);

	// Each undone, the last first: the row, the paste, the formula, the text.
	const undo = async (check: (rows: unknown[][]) => unknown, want: unknown) => {
		await grid.hover();
		await page.keyboard.press('Control+z');
		await expect.poll(async () => check(await sheetRows(page))).toEqual(want);
	};
	await undo((rows) => rows[0][0], 'Id');
	await undo((rows) => rows[2].length, 4);
	await undo((rows) => rows[1].length, 4);
	await undo((rows) => rows[1][1], 'Item 1');
	await expect(cell(page, 'Item 1')).toBeVisible();
});

test('pastes copied text starting with = as text, beside a formula (F27 review)', async ({ page }) => {
	await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
	await openBook(page);
	const grid = page.getByRole('grid', { name: 'Cells' });
	const typeAt = async (where: string, text: string) => {
		await nameBox(page).fill(where);
		await nameBox(page).press('Enter');
		await grid.hover();
		await page.keyboard.type(text);
		await page.keyboard.press('Enter');
	};
	await typeAt('e2', '=C2*1000');
	await typeAt('f2', "'=C2");
	await expect.poll(async () => (await sheetRows(page))[1].slice(4)).toEqual([1500, '=C2']);

	// E2:F2 copied and pasted at E4: the formula moves, the text stays text.
	await nameBox(page).fill('e2');
	await nameBox(page).press('Enter');
	await grid.hover();
	await page.keyboard.press('Shift+ArrowRight');
	await page.keyboard.press('Control+c');
	await nameBox(page).fill('e4');
	await nameBox(page).press('Enter');
	await grid.hover();
	await page.evaluate(() => {
		const dt = new DataTransfer();
		// What Copy gave the clipboard: text that would run as a formula elsewhere starts with ' (QA-21).
		dt.setData('text/plain', "1500\t'=C2");
		document.body.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
	});
	await expect.poll(async () => (await sheetRows(page))[3].slice(4)).toEqual([4500, '=C2']);
});

test('goes to the last of a million rows, and back (H60)', async ({ page }) => {
	await openBook(page);
	await nameBox(page).fill('c1048576');
	await nameBox(page).press('Enter');
	const heads = page.locator('.sg-heads-rows');
	await expect(heads.getByText('1048576', { exact: true })).toBeVisible();
	// Taller than a browser lays out, the scroll area stands for the sheet scaled.
	const space = await page.locator('.sg-space').evaluate((e) => e.getBoundingClientRect().height);
	expect(space).toBeLessThanOrEqual(10_000_000);

	// A click picks the row under the pointer.
	const box = await heads.getByText('1048570', { exact: true }).boundingBox();
	const grid = await page.getByRole('grid', { name: 'Cells' }).boundingBox();
	if (!box || !grid) throw new Error('not drawn');
	await page.mouse.click(grid.x + 20, box.y + box.height / 2);
	await expect(nameBox(page)).toHaveValue('A1048570');

	await page.getByRole('grid', { name: 'Cells' }).hover();
	await page.keyboard.press('Control+Home');
	await expect(cell(page, 'Id')).toBeVisible();
	await expect(heads.getByText('1', { exact: true })).toBeVisible();
});

test('inserts no rows while every row is selected; deleting them empties the sheet (H60)', async ({ page }) => {
	await openBook(page);
	// Column B selected: the Sheet menu's rows are greyed.
	await page.locator('.sg-heads-columns .sg-head', { hasText: /^B$/ }).click();
	await page.getByRole('button', { name: 'Sheet', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: 'Insert Rows Above' })).toBeDisabled();
	await expect(page.getByRole('menuitem', { name: 'Insert Columns Before' })).toBeEnabled();
	await page.keyboard.press('Escape');

	const grid = page.getByRole('grid', { name: 'Cells' });
	await grid.hover();
	await page.keyboard.press('Control+a');
	await page.keyboard.press('Control+Shift+=');
	await expect(page.locator('.toast-message', { hasText: 'Every row is selected' })).toBeVisible();

	await page.keyboard.press('Control+-');
	await expect.poll(() => sheetRows(page)).toEqual([]);
	await page.keyboard.press('Control+z');
	await expect(cell(page, 'Item 1')).toBeVisible();
});

test('says the file is gone when its folder is moved away (H60)', async ({ page }) => {
	const res = await page.request.put('/api/files/raw?path=books/prices.xlsx&overwrite=true', { data: book() });
	expect(res.ok()).toBeTruthy();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Spreadsheet', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).first().click();
	const dialog = page.getByRole('dialog', { name: 'Open Spreadsheet' });
	await dialog.getByRole('option', { name: /books/ }).dblclick();
	await dialog.getByRole('option', { name: /prices\.xlsx/ }).dblclick();
	await expect(cell(page, 'Item 1')).toBeVisible();

	const moved = await page.request.post('/api/files/move', { data: { path: 'books', folder: '', name: 'old-books' } });
	expect(moved.ok()).toBeTruthy();
	await expect(page.getByText('Couldn’t show this spreadsheet')).toBeVisible();
});

/** Two styles over the plain one: bold red text on yellow, and a number in `#,##0.00`. */
const STYLES =
	'<?xml version="1.0" encoding="UTF-8"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
	'<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00"/></numFmts>' +
	'<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFF0000"/><name val="Calibri"/></font></fonts>' +
	'<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
	'<fill><patternFill patternType="solid"><fgColor rgb="FFFFFF00"/></patternFill></fill></fills>' +
	'<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0"/><xf numFmtId="0" fontId="1" fillId="2"/><xf numFmtId="164" fontId="0" fillId="0"/></cellXfs>' +
	'</styleSheet>';

test("shows a sheet's row heights, styles and number formats (H62)", async ({ page }) => {
	const data = makeXlsx({ Styled: [[{ v: 'Total', s: 1 }, { v: 1234.5, s: 2 }], ['Plain', 2]] }, { parts: [['xl/styles.xml', STYLES]], heights: { 0: 30 } });
	const res = await page.request.put('/api/files/raw?path=styled.xlsx&overwrite=true', { data });
	expect(res.ok()).toBeTruthy();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Spreadsheet', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).first().click();
	await page.getByRole('dialog', { name: 'Open Spreadsheet' }).getByRole('option', { name: /styled\.xlsx/ }).dblclick();

	const total = cell(page, 'Total');
	await expect(total).toHaveCSS('font-weight', '700');
	await expect(total).toHaveCSS('background-color', 'rgb(255, 255, 0)');
	await expect(total).toHaveCSS('color', 'rgb(255, 0, 0)');
	// The number in its format, its value in the formula bar.
	await cell(page, '1,234.50').click();
	await expect(contents(page)).toHaveValue('1234.5');
	// The first row as tall as the file has it, 30 points; the second the sheet's own.
	const [first, second] = await Promise.all([total.boundingBox(), cell(page, 'Plain').boundingBox()]);
	expect(Math.round(first!.height)).toBe(40);
	expect(Math.round(second!.height)).toBe(20);
});

test('a dead key, an input method or an emoji starts a cell edit and keeps what is composed (QA-43)', async ({ page }) => {
	await openBook(page);
	const grid = page.getByRole('grid', { name: 'Cells' });
	await grid.hover();
	await cell(page, 'Item 1').click();
	// A dead key gives key "Dead" and no character: the field opens and takes the text composed
	// after it, which the browser delivers to the focused field (inserted here as it would be).
	await page.evaluate(() => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Dead', bubbles: true, cancelable: true })));
	const field = page.getByRole('textbox', { name: 'Cell', exact: true });
	await expect(field).toBeFocused();
	await page.keyboard.insertText('é');
	await page.keyboard.insertText('té');
	await page.keyboard.press('Enter');
	await expect(cell(page, 'été')).toBeVisible();
	// An emoji is two UTF-16 units: one key, one character.
	await cell(page, 'Item 2').click();
	await page.evaluate(() => window.dispatchEvent(new KeyboardEvent('keydown', { key: '😀', bubbles: true, cancelable: true })));
	await expect(field).toHaveValue('😀');
});

test('a change the engine refuses leaves no undo step (H207)', async ({ page }) => {
	await openBook(page);
	const grid = page.getByRole('grid', { name: 'Cells' });
	await cell(page, 'Item 1').click();
	await grid.hover();
	await page.keyboard.type('Kept');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await sheetRows(page))[1][1]).toBe('Kept');

	await page.route('**/api/spreadsheets/insert', (route) => route.fulfill({ status: 400, json: { detail: 'No room' } }));
	await cell(page, 'Item 2').click();
	await grid.hover();
	await page.keyboard.press('Control++');
	await expect(page.getByText(/Couldn.t change prices\.xlsx/).first()).toBeVisible();
	// Undo reaches the edit before it, not a step for the refused insert.
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await sheetRows(page))[1][1]).toBe('Item 1');
});

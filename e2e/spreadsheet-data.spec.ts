/* The Spreadsheet editor's Data menu and CSVs (docs/editors/spreadsheet.md#sorting-and-filtering):
   a sort through Sort…, an AutoFilter's column picked down to some values, and a CSV brought in
   as a new sheet, each read back from the engine and undone. */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';
import { makeXlsx } from './xlsx-file.ts';

const CITIES = ['Paris', 'Lyon', 'Nice', 'Lyon', 'Paris', 'Lille'];

async function openBook(page: Page): Promise<void> {
	const rows: (string | number)[][] = [['Id', 'City', 'Price']];
	CITIES.forEach((city, i) => rows.push([i + 1, city, (i % 3) * 10 + i]));
	const res = await page.request.put('/api/files/raw?path=cities.xlsx&overwrite=true', { data: makeXlsx({ Cities: rows }) });
	expect(res.ok()).toBeTruthy();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Spreadsheet', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).first().click();
	await page.getByRole('dialog', { name: 'Open Spreadsheet' }).getByRole('option', { name: /cities\.xlsx/ }).dblclick();
	await expect(page.getByRole('gridcell', { name: 'Lille', exact: true })).toBeVisible();
}

/** The cities column as the engine reads it now, and the sheet's hidden rows. */
async function cities(page: Page, sheet = 'Cities'): Promise<unknown[]> {
	const res = await page.request.get(`/api/spreadsheets/window?path=cities.xlsx&sheet=${sheet}&rows=8&columns=3`);
	return ((await res.json()).cells as unknown[][]).slice(1).map((r) => r[1]);
}

async function hidden(page: Page): Promise<number[]> {
	const res = await page.request.get('/api/spreadsheets/window?path=cities.xlsx&rows=8&columns=3');
	const runs: [number, number, number][] = (await res.json()).heights;
	return runs.filter(([, , px]) => px === 0).flatMap(([first, last]) => Array.from({ length: last - first + 1 }, (_, i) => first + i));
}

test('sorts by a column, filters it and undoes each (E156)', async ({ page }) => {
	await openBook(page);
	const grid = page.getByRole('grid', { name: 'Cells' });

	// Sort…: by City, descending, the header kept.
	await page.getByRole('gridcell', { name: 'Paris', exact: true }).first().click();
	await page.getByRole('button', { name: 'Data', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Sort…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Sort' });
	await dialog.getByRole('radio', { name: 'Descending' }).first().locator('..').click();
	await dialog.getByRole('button', { name: 'Sort' }).click();
	await expect.poll(() => cities(page)).toEqual(['Paris', 'Paris', 'Nice', 'Lyon', 'Lyon', 'Lille']);

	// AutoFilter, then City down to Lyon alone: the other rows hidden, the data as it was.
	await grid.hover();
	await page.keyboard.press('Control+Shift+L');
	const buttons = page.getByRole('button', { name: 'Filter this column' });
	await expect(buttons).toHaveCount(3);
	await buttons.nth(1).click();
	const tick = (name: string) => page.locator('label', { has: page.getByRole('checkbox', { name, exact: true }) }).click();
	await tick('All');
	await tick('Lyon');
	await page.getByRole('button', { name: 'OK' }).click();
	await expect.poll(() => hidden(page)).toEqual([1, 2, 3, 6]);
	await expect(page.getByRole('button', { name: 'Filtered: change the filter' })).toHaveCount(1);
	expect(await cities(page)).toEqual(['Paris', 'Paris', 'Nice', 'Lyon', 'Lyon', 'Lille']);

	// Undone: the filter, the AutoFilter, then the sort.
	for (const want of [[], [], ['Paris', 'Lyon', 'Nice', 'Lyon', 'Paris', 'Lille']]) {
		await grid.hover();
		await page.keyboard.press('Control+z');
		if (want.length) await expect.poll(() => cities(page)).toEqual(want);
		else await expect.poll(() => hidden(page)).toEqual([]);
	}
	await expect(page.getByRole('button', { name: 'Filter this column' })).toHaveCount(0);
});

test('brings a CSV in as a new sheet, formulas as text (E156)', async ({ page }) => {
	const csv = 'Code;Name;Amount\n007;=HYPERLINK("x");1,5\n012;Pen;3\n';
	const put = await page.request.put('/api/files/raw?path=prices.csv&overwrite=true', { data: Buffer.from(csv) });
	expect(put.ok()).toBeTruthy();
	await openBook(page);
	await page.getByRole('button', { name: 'Sheet', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Insert Sheet from CSV…' }).click();
	await page.getByRole('dialog', { name: 'Insert Sheet from CSV' }).getByRole('option', { name: /prices\.csv/ }).dblclick();
	const dialog = page.getByRole('dialog', { name: 'Insert Sheet from “prices.csv”' });
	await expect(dialog.getByRole('textbox', { name: 'Sheet name' })).toHaveValue('prices');
	await dialog.getByRole('button', { name: 'Insert' }).click();
	await expect(page.getByRole('tab', { name: 'prices' })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('gridcell', { name: '=HYPERLINK("x")', exact: true })).toBeVisible();
	const res = await page.request.get('/api/spreadsheets/window?path=cities.xlsx&sheet=prices&rows=3&columns=3');
	expect((await res.json()).cells).toEqual([
		['Code', 'Name', 'Amount'],
		['007', '=HYPERLINK("x")', '1,5'],
		['012', 'Pen', '3']
	]);

	await page.getByRole('grid', { name: 'Cells' }).hover();
	await page.keyboard.press('Control+z');
	await expect(page.getByRole('tab', { name: 'prices' })).toHaveCount(0);
});

test('an AutoFilter condition is set, by pointer and by keys, and Escape closes the panel', async ({ page }) => {
	await openBook(page);
	await page.getByRole('grid', { name: 'Cells' }).hover();
	await page.keyboard.press('Control+Shift+L');
	const button = page.getByRole('button', { name: 'Filter this column' }).nth(2);
	await button.click();
	const panel = page.getByRole('dialog', { name: 'Filter this column' });

	// Escape: a search typed is cleared first, then the panel closes, focus back on its button.
	await panel.getByRole('searchbox', { name: 'Find values' }).fill('2');
	await page.keyboard.press('Escape');
	await expect(panel).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(panel).toHaveCount(0);
	await expect(button).toBeFocused();

	await button.click();
	await panel.getByRole('combobox', { name: 'Condition' }).click();
	await page.getByRole('option', { name: 'Greater Than', exact: true }).click();
	await expect(panel).toBeVisible();
	await panel.getByRole('textbox', { name: 'Value' }).fill('10');
	await panel.getByRole('button', { name: 'OK' }).click();
	// Prices 0, 11, 22, 3, 14 and 25.
	await expect.poll(() => hidden(page)).toEqual([1, 4]);

	const filtered = page.getByRole('button', { name: 'Filtered: change the filter' });
	await filtered.click();
	await expect(panel.getByRole('textbox', { name: 'Value' })).toHaveValue('10');
	await page.keyboard.press('Escape');
	await expect(panel).toHaveCount(0);
	await expect(filtered).toBeFocused();

	// By keys, a condition is found and picked, and the keys leave the grid's cursor where it is.
	const cell = await page.getByRole('textbox', { name: 'Name Box' }).inputValue();
	await page.keyboard.press('Enter');
	await expect(panel.getByRole('textbox', { name: 'Value' })).toHaveValue('10');
	await panel.getByRole('combobox', { name: 'Condition' }).focus();
	await page.keyboard.press('Enter');
	await expect(page.getByRole('textbox', { name: 'Search Condition' })).toBeFocused();
	await page.keyboard.type('greater or equal');
	await page.keyboard.press('Enter');
	await expect(panel).toBeVisible();
	await expect(panel.getByRole('combobox', { name: 'Condition' })).toContainText('Greater Than or Equal');
	await page.keyboard.press('ArrowDown');
	await expect(page.getByRole('textbox', { name: 'Name Box' })).toHaveValue(cell);
});

/* The Database editor (docs/editors/database.md). */

import { expect, openLayout, test, undoable } from './fixtures.ts';
import type { Page } from '@playwright/test';

test.use({ viewport: { width: 1400, height: 800 } });

async function showNotes(page: Page) {
	const fields = Array.from({ length: 12 }, (_, i) => `field_${i}: 'a fairly long value for field ${i}'`).join(', ');
	await page.request.post('/api/database/execute', { data: { query: `FOR $n IN 0..5 { CREATE notes CONTENT { title: 'Note ' + <string>$n, ${fields} }; };` } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Database', exact: true }).click();
	await expect(page.locator('tbody tr')).toHaveCount(5);
	return (name: string) => page.locator('th').filter({ has: page.getByRole('button', { name, exact: true }) });
}

test('a column’s width is dragged at its heading’s edge, kept with the area, and fits again on a double-click (c32a)', async ({ page }) => {
	const heading = await showNotes(page);
	const column = heading('field_1');
	const before = (await column.boundingBox())!.width;
	const edge = (await column.locator('[data-column-edge]').boundingBox())!;
	await page.mouse.move(edge.x + edge.width / 2, edge.y + edge.height / 2);
	await page.mouse.down();
	await page.mouse.move(edge.x - 100, edge.y + 5, { steps: 4 });
	await page.mouse.up();
	await expect.poll(async () => (await column.boundingBox())!.width).toBeLessThan(before - 90);
	const narrowed = (await column.boundingBox())!.width;
	// Its values are cut short to fit, and the column stays that wide however the table is.
	const cell = page.locator('tbody tr').first().locator('td').nth(await column.evaluate((th) => (th as HTMLTableCellElement).cellIndex));
	expect(Math.abs((await cell.boundingBox())!.width - narrowed)).toBeLessThan(1);
	// Kept with the area, in the layout.
	await expect.poll(async () => JSON.stringify(await (await page.request.get('/api/layout')).json())).toContain('"field_1":');
	await page.reload();
	await expect.poll(async () => Math.round((await heading('field_1').boundingBox())!.width)).toBe(Math.round(narrowed));
	await heading('field_1').locator('[data-column-edge]').dblclick();
	await expect.poll(async () => (await heading('field_1').boundingBox())!.width).toBeGreaterThan(before - 2);
});

test('a heading’s right-click and View › Columns choose which columns show (Q17)', async ({ page }) => {
	const heading = await showNotes(page);
	await heading('title').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'field_3', exact: true }).click();
	await expect(heading('field_3')).toHaveCount(0);
	await expect(heading('field_4')).toHaveCount(1);
	// The id always shows.
	await heading('title').click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'id', exact: true })).toBeDisabled();
	await page.getByRole('menuitem', { name: 'Show All Columns', exact: true }).click();
	await expect(heading('field_3')).toHaveCount(1);
	const header = page.getByRole('toolbar', { name: 'Database header' });
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Columns' }).hover();
	await page.getByRole('menuitem', { name: 'title', exact: true }).click();
	await expect(heading('title')).toHaveCount(0);
});

test('records selected together are deleted as one undo step (8aaa)', async ({ page }) => {
	await showNotes(page);
	const rows = page.locator('tbody tr');
	await rows.nth(0).click();
	await rows.nth(2).click({ modifiers: ['Shift'] });
	await rows.nth(4).click({ modifiers: ['Control'] });
	await expect(page.locator('tbody tr[aria-selected="true"]')).toHaveCount(4);
	await rows.nth(1).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete 4 Records' }).click();
	await expect(rows).toHaveCount(1);
	await undoable(page, 'Delete Records');
	await page.keyboard.press('Control+z');
	await expect(rows).toHaveCount(5);
});

test('the sidebar lists a record’s edges, relates and unrelates it, and an edge shows its ends (704b)', async ({ page }) => {
	await showNotes(page);
	await page.request.post('/api/database/execute', { data: { query: "CREATE people:tim SET name = 'Tim'" } });
	await page.locator('tbody tr').filter({ hasText: 'Note 0' }).click();
	const sidebar = page.locator('.rs');
	await expect(sidebar.getByText('No edges to or from this record.')).toBeVisible();
	await sidebar.getByRole('button', { name: 'Relate…' }).click();
	const dialog = page.getByRole('dialog');
	await dialog.getByRole('combobox', { name: 'Edge table' }).fill('written_by');
	await dialog.getByRole('combobox', { name: 'Table', exact: true }).click();
	await page.getByRole('option', { name: 'notes' }).click();
	const record = dialog.getByRole('combobox', { name: 'Record' });
	await record.fill('Note 3');
	await page.getByRole('option').filter({ hasText: 'Note 3' }).click();
	await dialog.getByRole('button', { name: 'Relate', exact: true }).click();
	await expect(dialog).toHaveCount(0);
	const rows = sidebar.locator('.re-row');
	await expect(rows).toHaveCount(1);
	await expect(rows.first()).toContainText('written_by');
	// A second edge, to it, by its id typed whole.
	await sidebar.getByRole('button', { name: 'Relate…' }).click();
	await dialog.getByRole('combobox', { name: 'Edge table' }).fill('wrote');
	await dialog.getByText('To this record').click();
	await dialog.getByRole('combobox', { name: 'Record' }).fill('people:tim');
	await dialog.getByRole('button', { name: 'Relate', exact: true }).click();
	await expect(rows).toHaveCount(2);
	// An edge's own record shows its ends, which show their records.
	await rows.filter({ hasText: 'wrote' }).getByRole('button', { name: 'Edge menu' }).click();
	await page.getByRole('menuitem', { name: 'Show Edge' }).click();
	await expect(sidebar.getByText('people:tim', { exact: true })).toBeVisible();
	await sidebar.getByRole('button', { name: 'Show people:tim' }).click();
	await expect(sidebar.locator('.rs-id-text')).toHaveText('people:tim');
	await expect(rows).toHaveCount(1);
	// Unrelate, undone.
	await rows.first().getByRole('button', { name: 'Edge menu' }).click();
	await page.getByRole('menuitem', { name: 'Unrelate' }).click();
	await expect(sidebar.getByText('No edges to or from this record.')).toBeVisible();
	await undoable(page, 'Unrelate');
	await page.keyboard.press('Control+z');
	await expect(rows).toHaveCount(1);
});

test('the Graph view draws a record’s edges and a table’s, capped, and selects for the sidebar (704b)', async ({ page }) => {
	await showNotes(page);
	await page.request.post('/api/database/execute', {
		data: { query: "CREATE people:tim SET name = 'Tim'; FOR $n IN (SELECT VALUE id FROM notes) { RELATE people:tim->wrote->$n; };" }
	});
	// From the record selected: it, its five notes and the edges.
	await page.locator('tbody tr').filter({ hasText: 'Note 0' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Show in Graph' }).click();
	const bar = page.locator('.gv-bar');
	await expect(bar).toContainText('2 records');
	await expect(bar).toContainText('1 edge');
	await expect(page.locator('.rs-id-text')).toHaveText(/^notes:/);
	// The sidebar's link to a record drawn selects it; From Selected starts from it: Tim and his notes.
	await page.locator('.re-row').getByRole('button').filter({ hasText: 'people:tim' }).click();
	await expect(page.locator('.rs-id-text')).toHaveText('people:tim');
	await expect(bar).toContainText('2 records');
	await page.getByRole('button', { name: 'From Selected' }).click();
	await expect(bar).toContainText('6 records');
	await expect(bar).toContainText('5 edges');
	// A table of many: drawn up to the cap, the rest counted.
	await page.request.post('/api/database/execute', { data: { query: 'FOR $n IN 0..400 { CREATE many SET n = $n; };' } });
	await page.getByText('many', { exact: true }).click();
	await expect(bar).toContainText('150 records');
	await expect(bar).toContainText('250 more not shown');
});

test('clicking a heading’s empty space sorts by its column (QA-126)', async ({ page }) => {
	const heading = await showNotes(page);
	const column = heading('field_1');
	const box = (await column.boundingBox())!;
	// Below the label, inside the heading, then off to its side.
	await page.mouse.click(box.x + box.width / 2, box.y + box.height - 3);
	await expect(column).toHaveAttribute('aria-sort', 'ascending');
	await page.mouse.click(box.x + box.width - 16, box.y + 4);
	await expect(column).toHaveAttribute('aria-sort', 'descending');
});

test('the Query view runs a query and keeps it in Recent, without ownership warnings (QA-124)', async ({ page }) => {
	await showNotes(page);
	await page.getByRole('radio', { name: 'Query' }).locator('..').click();
	const box = page.getByRole('textbox', { name: 'SurrealQL' });
	await box.click();
	await page.keyboard.type('SELECT title FROM notes');
	await page.keyboard.press('Control+Enter');
	await expect(page.locator('.qv-results tbody tr')).toHaveCount(5);
	await page.getByText('Read Only', { exact: true }).click();
	await expect(page.getByText('Execute can change anything')).toBeVisible();
	await page.getByRole('button', { name: 'Recent' }).click();
	await expect(page.getByRole('menuitem', { name: 'SELECT title FROM notes' })).toBeVisible();
});

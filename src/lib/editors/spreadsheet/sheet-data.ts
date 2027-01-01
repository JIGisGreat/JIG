/* The Spreadsheet editor's Data menu's changes (docs/editors/spreadsheet.md#sorting-and-filtering):
   rows sorted, the AutoFilter set, changed and taken off, and a CSV brought in as a sheet, each
   through its operation's endpoint (`/api/spreadsheets/sort`, `filter`, `import`) and each an undo
   step, as `sheet-edits.ts` makes the editor's other changes. */

import { engineCallOrThrow, report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { baseName } from '../files/files.svelte.ts';
import { cellName, columnName } from './cells.ts';
import { change, SHIFTS } from './sheet-edits.ts';
import type { SheetView } from './sheet-view.svelte.ts';
import type { ColumnFilter } from './sheets.svelte.ts';

/** What JIG sorts and filters: an XLSX's or XLSM's cells. */
export const sorts = (path: string | null) => !!path && SHIFTS.includes(path.split('.').pop()?.toLowerCase() ?? '');

/** The cells a Data command works on, from 0, ends included: the selection when it's more than
    one cell, else every cell in use from A1. */
export function dataArea(view: SheetView): { top: number; left: number; bottom: number; right: number } | null {
	const s = view.used;
	if (s && (s.bottom > s.top || s.right > s.left)) return s;
	const rows = view.meta?.rows ?? 0;
	const columns = view.meta?.columns ?? 0;
	return rows && columns ? { top: 0, left: 0, bottom: rows - 1, right: columns - 1 } : null;
}

const rangeOf = (a: { top: number; left: number; bottom: number; right: number }) => `${cellName(a.top, a.left)}:${cellName(a.bottom, a.right)}`;

/** Whether the area's first row looks like a header, as Calc guesses one: all text, and bold
    or above a row that isn't all text. An AutoFilter's first row always is. */
export function guessHeader(view: SheetView, a: { top: number; left: number; bottom: number; right: number }): boolean {
	const f = view.meta?.filter;
	if (f && f.top === a.top && f.left === a.left) return true;
	if (a.bottom <= a.top) return false;
	const columns = Array.from({ length: Math.min(a.right - a.left + 1, 200) }, (_, i) => a.left + i);
	const first = columns.map((c) => view.value(a.top, c));
	if (!first.some((v) => v !== null) || first.some((v) => v !== null && typeof v !== 'string')) return false;
	const bold = columns.some((c) => view.look(a.top, c)?.bold);
	const below = columns.map((c) => view.value(a.top + 1, c));
	return bold || below.some((v) => v !== null && typeof v !== 'string');
}

/** A sort key: a column from 0, and whether it's largest first. */
export interface SortKey {
	column: number;
	descending: boolean;
}

/** Sort the area's rows by `keys`, its first row left where it is with `header`. */
export function sortRows(view: SheetView, keys: SortKey[], header: boolean, area = dataArea(view)): Promise<void> {
	const { path, sheet } = view.space;
	if (!area || !keys.length) return Promise.resolve();
	const by = keys.map((k) => ({ column: columnName(k.column), descending: k.descending }));
	const body = { path, sheet: view.meta?.sheet ?? sheet, range: rangeOf(area), by, header };
	return busy(view, change(view, t('Sort'), () => engineCallOrThrow('POST', '/api/spreadsheets/sort', body)));
}

/** Sort Ascending or Descending: by the selected cell's column, the header guessed. The
    AutoFilter's cells when there is one and the selection is in it. */
export function quickSort(view: SheetView, descending: boolean): Promise<void> {
	const f = view.meta?.filter;
	const [r, c] = view.space.cell;
	const inside = f && r >= f.top && r <= f.bottom && c >= f.left && c <= f.right;
	const area = inside ? f : dataArea(view);
	if (!area) return Promise.resolve();
	const column = Math.min(Math.max(c, area.left), area.right);
	return sortRows(view, [{ column, descending }], guessHeader(view, area), area);
}

// ── The AutoFilter ───────────────────────────────────────────────────────────

/** AutoFilter (Ctrl+Shift+L): the filter put on the area, its first row the header, or taken
    off when the sheet has one. */
export function toggleFilter(view: SheetView): Promise<void> {
	const { path, sheet } = view.space;
	const name = view.meta?.sheet ?? sheet;
	if (view.meta?.filter) {
		const body = { path, sheet: name, remove: true };
		return busy(view, change(view, t('Remove AutoFilter'), () => engineCallOrThrow('POST', '/api/spreadsheets/filter', body)));
	}
	const area = dataArea(view);
	if (!area) {
		report('info', rpt('The sheet has no cells to filter.'), {}, 3000);
		return Promise.resolve();
	}
	const body = { path, sheet: name, range: rangeOf(area), filters: {} };
	return busy(view, change(view, t('AutoFilter'), () => engineCallOrThrow('POST', '/api/spreadsheets/filter', body)));
}

/** A column's filter set (null clears it), the others kept: an undo step. */
export function filterColumn(view: SheetView, column: number, filter: ColumnFilter | null): Promise<void> {
	const f = view.meta?.filter;
	if (!f) return Promise.resolve();
	const columns: Record<string, ColumnFilter> = {};
	for (const [c, kept] of Object.entries(f.columns)) if (Number(c) !== column) columns[columnName(Number(c))] = kept;
	if (filter) columns[columnName(column)] = filter;
	return setFilters(view, columns, filter ? t('Filter') : t('Clear Filter'));
}

/** Reset Filter: every column's filter cleared, the AutoFilter kept. */
export function resetFilter(view: SheetView): Promise<void> {
	return setFilters(view, {}, t('Reset Filter'));
}

function setFilters(view: SheetView, filters: Record<string, ColumnFilter>, name: string): Promise<void> {
	const f = view.meta?.filter;
	const { path, sheet } = view.space;
	if (!f) return Promise.resolve();
	const body = { path, sheet: view.meta?.sheet ?? sheet, range: rangeOf(f), filters };
	return busy(view, change(view, name, () => engineCallOrThrow('POST', '/api/spreadsheets/filter', body)));
}

// ── A CSV brought in ─────────────────────────────────────────────────────────

/** Insert Sheet from CSV: the file's rows as a new sheet at the end, named for the file, shown
    once it's there. */
export function importCsv(view: SheetView, csv: string, sheetName: string, delimiter: string, encoding: string): Promise<void> {
	const { path } = view.space;
	const was = view.meta?.sheet ?? '';
	const body = { path, csv, sheet: sheetName, delimiter, encoding };
	const shown = (name: string) => () => {
		view.space.sheet = name;
		view.space.cell = [0, 0];
	};
	const send = () => engineCallOrThrow('POST', '/api/spreadsheets/import', body);
	// Back on the sheet shown before as it's undone, before the file loses the new one, or the
	// change would be read for a sheet that's gone.
	return busy(view, change(view, t('Insert Sheet from CSV'), send, shown(sheetName), undefined, false, shown(was)));
}

/** A name for a sheet from a CSV's file name that the workbook hasn't, as Calc names one. */
export function sheetNameFor(view: SheetView, csv: string): string {
	const stem = baseName(csv).replace(/\.[^.]+$/, '').replace(/[[\]:*?/\\]/g, ' ').trim().slice(0, 28) || 'Sheet';
	const taken = new Set((view.meta?.sheets ?? []).map((s) => s.name.toLowerCase()));
	let name = stem;
	for (let n = 2; taken.has(name.toLowerCase()); n++) name = `${stem}_${n}`;
	return name;
}

/** A change shown under way in the editor's footer until it's made: a big sheet's takes
    seconds. */
function busy(view: SheetView, done: Promise<void>): Promise<void> {
	view.working++;
	return done.finally(() => view.working--);
}

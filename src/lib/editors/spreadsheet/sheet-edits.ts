/* The Spreadsheet editor's changes (docs/editors/spreadsheet.md#editing): cells set and cleared,
   rows, columns and sheets inserted and deleted, each through the engine's operation that its node
   runs (`/api/spreadsheets/…`), and each an undo step. A change writes the file at once, as
   the nodes do; the file's bytes are kept from before it and after it, and undoing writes the
   ones before back, so a step comes back exactly, styles and references to cells deleted too,
   and redoing the ones after; each only while the file is as the step left it, or the step is
   refused (`files/file-steps.ts`). One change to a file at a time, in the order made, so each
   keeps the file as the one before left it. */

import { engineCallOrThrow, report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { fileStep } from '../files/file-steps.ts';
import { baseName, q } from '../files/files.svelte.ts';
import { cellName, columnName, typed, type CellValue } from './cells.ts';
import type { SheetView } from './sheet-view.svelte.ts';

/** What JIG changes: cells and sheets of these. */
export const CHANGES = ['xlsx', 'xlsm', 'ods'];
/** And rows and columns of these. */
export const SHIFTS = ['xlsx', 'xlsm'];

const kind = (path: string) => path.split('.').pop()?.toLowerCase() ?? '';
export const changes = (path: string | null) => !!path && CHANGES.includes(kind(path));
export const shifts = (path: string | null) => !!path && SHIFTS.includes(kind(path));

// ── Making a change ──────────────────────────────────────────────────────────

/** Each file's changes, in turn. */
const queues = new Map<string, Promise<unknown>>();

function inTurn<T>(path: string, job: () => Promise<T>): Promise<T> {
	const done = (queues.get(path) ?? Promise.resolve()).catch(() => {}).then(job);
	queues.set(path, done);
	return done;
}

/** Make a change to the view's file, `send` its request, as an undo step named `name`; `after`
    runs once it's made and again each time it's redone, `undone` each time it's undone, and
    `deletes` is for a change that deleted something (its sound); `leaving` runs before an
    undo. */
export function change(view: SheetView, name: string, send: () => Promise<unknown>, after?: () => void, undone?: () => void, deletes = false, leaving?: () => void): Promise<void> {
	const path = view.space.path;
	if (!path) return Promise.resolve();
	const into = history.into;
	return inTurn(path, async () => {
		const step = await fileStep(path, send, (job) => inTurn(path, job));
		after?.();
		history.push(
			{
				name,
				undo: async () => {
					if (view.space.path === path) leaving?.();
					await step.undo();
					if (view.space.path === path) undone?.();
				},
				redo: async () => {
					await step.redo();
					if (view.space.path === path) after?.();
				},
				where: () => baseName(path),
				size: step.size,
				deletes
			},
			into
		);
	}).catch((e: unknown) => {
		view.reload(true);
		report('error', rpt("Couldn't change {name}: {error}", { name: baseName(path), error: e instanceof Error ? e.message : String(e) }));
	});
}

// Thrown on failure, so a change the engine refuses leaves no undo step.
const post = (url: string, body: Record<string, unknown>) => () => engineCallOrThrow('POST', url, body);

// ── Cells ────────────────────────────────────────────────────────────────────

/** Set `values` (rows of them) from row `r` and column `c`, shown at once until the file's
    read again. `formulas` is for every cell, or a flag a cell, as cells copied are pasted, so
    copied text starting with = stays text. With `from`, they're formulas copied from that cell,
    moved as pasting moves them. */
export function setCells(view: SheetView, name: string, r: number, c: number, values: CellValue[][], formulas: boolean | boolean[][], from = '', deletes = false): Promise<void> {
	const { path, sheet } = view.space;
	const body = { path, sheet: view.meta?.sheet ?? sheet, cell: cellName(r, c), values, formulas, copied_from: from };
	// A formula's value comes once it's computed.
	values.forEach((row, i) =>
		row.forEach((v, j) => {
			const formula = typeof formulas === 'boolean' ? formulas : formulas[i]?.[j] === true;
			if (!(formula && typeof v === 'string' && v.startsWith('='))) view.put(r + i, c + j, v);
		})
	);
	return change(view, name, post('/api/spreadsheets/cells', body), undefined, undefined, deletes);
}

/** What's typed into a cell, set: Edit Cell. */
export function enter(view: SheetView, r: number, c: number, text: string): Promise<void> {
	const { value, formula } = typed(text);
	if (value === null && view.value(r, c) === null && view.formula(r, c) === undefined) return Promise.resolve();
	return setCells(view, t('Edit Cell'), r, c, [[value]], formula);
}

/** Delete Contents: the selection's cells in use emptied (Cut empties them too). */
export function clear(view: SheetView, name = t('Delete Contents')): Promise<void> {
	const s = view.used;
	if (!s) return Promise.resolve();
	const values = Array.from({ length: s.bottom - s.top + 1 }, () => Array<CellValue>(s.right - s.left + 1).fill(null));
	return setCells(view, name, s.top, s.left, values, false, '', true);
}

// ── Rows and columns ─────────────────────────────────────────────────────────

/** Whether rows (or columns) can be inserted: not while the selection is all of them, whole
    columns or every cell (for rows), as so many would push every cell off the sheet; Calc's
    are greyed then too. */
export const insertable = (view: SheetView, of: 'row' | 'column') => view.lines !== 'all' && view.lines !== (of === 'row' ? 'column' : 'row');

/** Insert as many rows (or columns) as are selected, before the selection or after it. */
export function insertLines(view: SheetView, of: 'row' | 'column', after: boolean): Promise<void> {
	if (!insertable(view, of)) {
		report('info', of === 'row' ? rpt('Every row is selected, and inserting as many would push every cell off the sheet.') : rpt('Every column is selected, and inserting as many would push every cell off the sheet.'), {}, 3000);
		return Promise.resolve();
	}
	const s = view.selection;
	const [first, last] = of === 'row' ? [s.top, s.bottom] : [s.left, s.right];
	const at = after ? last + 1 : first;
	const name = of === 'row' ? t('Insert Rows') : t('Insert Columns');
	return change(view, name, post('/api/spreadsheets/insert', lineBody(view, of, at, last - first + 1)));
}

/** Delete the rows (or columns) the selection is on. */
export function deleteLines(view: SheetView, of: 'row' | 'column'): Promise<void> {
	const s = view.selection;
	const [first, last] = of === 'row' ? [s.top, s.bottom] : [s.left, s.right];
	const name = of === 'row' ? t('Delete Rows') : t('Delete Columns');
	return change(view, name, post('/api/spreadsheets/delete', lineBody(view, of, first, last - first + 1)), undefined, undefined, true);
}

function lineBody(view: SheetView, of: 'row' | 'column', at: number, count: number) {
	const { path, sheet } = view.space;
	return { path, sheet: view.meta?.sheet ?? sheet, of, at: of === 'row' ? String(at + 1) : columnName(at), count };
}

// ── Sheets ───────────────────────────────────────────────────────────────────

/** Insert Sheet: an empty sheet after the one shown, named as Calc names one (Sheet2), and
    shown. */
export function insertSheet(view: SheetView): Promise<void> {
	const meta = view.meta;
	const { path } = view.space;
	if (!meta || !path) return Promise.resolve();
	const taken = new Set(meta.sheets.map((s) => s.name.toLowerCase()));
	let n = meta.sheets.length + 1;
	while (taken.has(`sheet${n}`)) n++;
	const name = `Sheet${n}`;
	const was = meta.sheet;
	const body = { path, name, position: meta.index + 2 };
	return change(view, t('Insert Sheet'), post('/api/spreadsheets/sheets', body), () => showSheet(view, name), () => showSheet(view, was));
}

/** Delete Sheet: the sheet shown, the one beside it shown in its place. */
export function deleteSheet(view: SheetView): Promise<void> {
	const meta = view.meta;
	const { path } = view.space;
	if (!meta || !path) return Promise.resolve();
	const was = meta.sheet;
	const shown = meta.sheets.filter((s) => !s.hidden && !s.chart);
	if (shown.length < 2) {
		report('info', rpt('A workbook keeps one sheet shown, so the last can’t be deleted.'), {}, 3000);
		return Promise.resolve();
	}
	const at = shown.findIndex((s) => s.name === was);
	const next = shown[at + 1] ?? shown[at - 1];
	const send = () => engineCallOrThrow('DELETE', `/api/spreadsheets/sheets?${q({ path, sheet: was })}`);
	return change(view, t('Delete Sheet'), send, () => showSheet(view, next.name), () => showSheet(view, was), true);
}

function showSheet(view: SheetView, name: string): void {
	view.space.sheet = name;
	view.space.cell = [0, 0];
	view.go(0, 0);
}

/** New Spreadsheet: an empty XLSX or ODS made where the file dialog said, given back for opening.
    Making a file isn't an undo step, as saving one isn't. */
export async function newSpreadsheet(path: string): Promise<string | null> {
	try {
		const made = await engineCallOrThrow<{ path: string }>('POST', '/api/spreadsheets', { path });
		return made?.path ?? null;
	} catch (e) {
		report('error', rpt("Couldn't make {name}: {error}", { name: baseName(path), error: message(e) }));
		return null;
	}
}

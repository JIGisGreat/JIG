/* Copying and pasting cells (docs/editors/spreadsheet.md#copying-and-pasting), as Calc does: the
   cells copied go to the clipboard as text, a row a line and a tab between cells, each as it's
   shown, so any program takes them, text that starts as a formula would with ' before it, so
   another spreadsheet doesn't run it (`formulaSafe`). Pasted back into JIG, the formulas come with them, their
   relative references moved as far as they're pasted from where they were copied, and only the
   cells that were formulas pasted as formulas; text from elsewhere is read as typed, but its = is
   text, as a page's or a model's could run a formula. */

import { report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { copyText } from '#lib/utils/clipboard.ts';
import { cellName, formulaSafe, parseText, typed, type CellValue } from './cells.ts';
import { clear, setCells } from './sheet-edits.ts';
import { readWindow, shown } from './sheets.svelte.ts';
import type { Selection, SheetView } from './sheet-view.svelte.ts';

/** The most cells copied at once. */
export const MOST_COPIED = 1_000_000;

/** The cells copied last, as JIG pastes them: what the clipboard was given, to know them again,
    each cell's formula or value, which were formulas, and the top left cell they were copied
    from. */
let copied: { text: string; cells: CellValue[][]; formulas: boolean[][]; from: string } | null = null;

/** A copy still reading its cells, which a paste waits for, or a paste right after Ctrl+C would
    take JIG's own cells as text from elsewhere and lose their formulas. */
let copying: Promise<boolean> | null = null;

/** Every cell of `s`, each its formula or value, read from the engine a window at a time. */
async function cellsOf(view: SheetView, s: Selection): Promise<{ values: CellValue[][]; formulas: (string | undefined)[][] }> {
	const { path } = view.space;
	const sheet = view.meta?.sheet ?? view.space.sheet;
	const height = s.bottom - s.top + 1;
	const width = s.right - s.left + 1;
	const values = Array.from({ length: height }, () => Array<CellValue>(width).fill(null));
	const formulas = Array.from({ length: height }, () => Array<string | undefined>(width).fill(undefined));
	if (!path) return { values, formulas };
	for (let r = s.top; r <= s.bottom; r += 500) {
		for (let c = s.left; c <= s.right; c += 200) {
			const w = await readWindow(path, sheet, r, c, Math.min(500, s.bottom - r + 1), Math.min(200, s.right - c + 1));
			w.cells.forEach((row, i) => row.forEach((v, j) => (values[r - s.top + i][c - s.left + j] = v)));
			for (const [fr, fc, text] of w.formulas) formulas[fr - s.top][fc - s.left] = text;
		}
	}
	return { values, formulas };
}

/** The text a cell gives the clipboard: quoted when it holds a tab, a line or a quote. */
const field = (text: string) => (/[\t\n\r"]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text);

/** Copy the selection's cells in use; true when they were. */
export function copy(view: SheetView): Promise<boolean> {
	const run = copyCells(view);
	copying = run;
	void run.finally(() => {
		if (copying === run) copying = null;
	});
	return run;
}

async function copyCells(view: SheetView): Promise<boolean> {
	const s = view.used;
	if (!s) return false;
	if ((s.bottom - s.top + 1) * (s.right - s.left + 1) > MOST_COPIED) {
		report('info', rpt('JIG copies a million cells at most.'), {}, 3000);
		return false;
	}
	try {
		const { values, formulas } = await cellsOf(view, s);
		const text = values.map((row) => row.map((v) => field(typeof v === 'string' ? formulaSafe(v) : shown(v))).join('\t')).join('\n');
		const cells = values.map((row, i) => row.map((v, j) => formulas[i][j] ?? v));
		const marks = formulas.map((row) => row.map((f) => f !== undefined));
		copied = { text, cells, formulas: marks, from: cellName(s.top, s.left) };
		await copyText(text);
		return true;
	} catch (e) {
		report('error', rpt("Couldn't copy: {error}", { error: e instanceof Error ? e.message : String(e) }));
		return false;
	}
}

/** Cut: copied, then emptied, one undo step. */
export async function cut(view: SheetView): Promise<void> {
	if (await copy(view)) await clear(view, t('Cut'));
}

/** Paste `text` at the selection's top left: the cells JIG copied, with their formulas, when it's
    theirs, else the text read as typed. */
export async function paste(view: SheetView, text: string): Promise<void> {
	const s = view.selection;
	if (copying) await copying;
	if (copied && text === copied.text) return setCells(view, t('Paste'), s.top, s.left, copied.cells, copied.formulas, copied.from);
	const rows = parseText(text).map((row) => row.map((cell) => typed(cell).value));
	if (!rows.length) return;
	return setCells(view, t('Paste'), s.top, s.left, rows, false);
}

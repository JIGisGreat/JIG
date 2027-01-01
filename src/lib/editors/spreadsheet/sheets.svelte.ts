/* Spreadsheets for the Spreadsheet editor (docs/editors/spreadsheet.md): the engine's windows of a
   sheet (`/api/spreadsheets/window`), the area's state, cells' names (B12), how a value is shown,
   and opening a file in a Spreadsheet editor. The engine reads the file and keeps the sheet; the
   editor holds the view. */

import { api } from '#lib/graph/workflow.svelte.ts';
import { space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { opensContent } from '#lib/app/editor-sockets.ts';
import { locale } from '#lib/i18n/i18n.svelte.ts';
import { q, type FileEntry } from '../files/files.svelte.ts';
import type { CellValue } from './cells.ts';
import type { Look } from './sheet-looks.ts';

export type { CellValue };

/** What calamine reads: an XLSX, XLSM, XLSB, XLS or ODS. CSV opens as text. */
export const SPREADSHEET_TYPES = ['xlsx', 'xlsm', 'xlsb', 'xls', 'ods'];

export const isSpreadsheet = (e: Pick<FileEntry, 'kind' | 'extension'>): boolean =>
	e.kind === 'file' && SPREADSHEET_TYPES.includes(e.extension.toLowerCase());

export interface SheetSpace extends Record<string, unknown> {
	/** The file shown, the engine's full path. */
	path: string | null;
	/** The sheet shown, by name; empty for the first shown. */
	sheet: string;
	/** The cell selected, its row and column from 0. */
	cell: [number, number];
	sidebar: boolean;
}

export function sheetSpace(area: AreaLeaf): SheetSpace {
	return areaSpace<SheetSpace>(area, 'spreadsheet', () => ({ path: null, sheet: '', cell: [0, 0], sidebar: false }));
}

export interface SheetInfo {
	name: string;
	hidden: boolean;
	chart: boolean;
}

/** One condition of a column's filter: Filter Rows' operations. */
export interface FilterCondition {
	operation: string;
	value: string;
}

/** A column's filter: the values it shows (null for empty cells), or one or two conditions. */
export type ColumnFilter = { values: (string | null)[] } | { conditions: FilterCondition[]; any: boolean };

/** A sheet's AutoFilter: its cells from 0, the first row the header, and each column's filter
    by the column's place from 0. */
export interface SheetFilter {
	top: number;
	left: number;
	bottom: number;
	right: number;
	columns: Record<string, ColumnFilter>;
}

/** What every window says of its sheet and workbook. */
export interface SheetMeta {
	sheet: string;
	index: number;
	sheets: SheetInfo[];
	rows: number;
	columns: number;
	/** `[first, last, px]`, columns from 0; every other column is `width` px. */
	widths: [number, number, number][];
	width: number;
	/** Rows likewise, a hidden one 0 px. */
	heights: [number, number, number][];
	height: number;
	format: string;
	metadata: Record<string, string>;
	filter: SheetFilter | null;
}

export interface SheetWindow extends SheetMeta {
	top: number;
	left: number;
	cells: CellValue[][];
	formulas: [number, number, string][];
	/** `[row, column, style]` of the cells not plain, each style's look in `styles`. */
	looks: [number, number, number][];
	styles: Record<string, Look>;
	/** `[row, column, text, colour?]` of the cells their number format shows otherwise. */
	shown: [number, number, string, string?][];
}

export async function readWindow(path: string, sheet: string, top: number, left: number, rows: number, columns: number): Promise<SheetWindow> {
	const params = { path, sheet, top: String(top), left: String(left), rows: String(rows), columns: String(columns) };
	return api(`/api/spreadsheets/window?${q(params)}`);
}

// ── Values ───────────────────────────────────────────────────────────────────

let format: { locale: string; numbers: Intl.NumberFormat } | null = null;

/** A value as its cell shows it: a number in the locale, up to 12 digits as a spreadsheet's
    General format has them, TRUE or FALSE, text and dates as they came. */
export function shown(v: CellValue): string {
	if (v === null) return '';
	if (typeof v === 'boolean') return v ? 'TRUE' : 'FALSE';
	if (typeof v === 'number') {
		if (format?.locale !== locale()) format = { locale: locale(), numbers: new Intl.NumberFormat(locale(), { maximumSignificantDigits: 12, useGrouping: false }) };
		return format.numbers.format(v);
	}
	return v;
}

/** Where a value sits in its cell: numbers at the end, booleans and errors centred, text at the
    start, as LibreOffice Calc has them. */
export function alignment(v: CellValue): 'start' | 'end' | 'center' {
	if (typeof v === 'number') return 'end';
	if (typeof v === 'boolean' || (typeof v === 'string' && /^#[A-Z/0]+[!?]?$|^#N\/A$/.test(v))) return 'center';
	return 'start';
}

// ── Opening ──────────────────────────────────────────────────────────────────

/** The spreadsheets opened this session, newest first: the header's browser. */
export const opened = $state<{ paths: string[] }>({ paths: [] });

export function remember(path: string): void {
	opened.paths = [path, ...opened.paths.filter((p) => p !== path)].slice(0, 20);
}

/** Show a spreadsheet in an area, from its first sheet. */
export function showIn(area: AreaLeaf, path: string): void {
	sheetIn(sheetSpace(area), path);
}

function sheetIn(s: SheetSpace, path: string): void {
	if (s.path !== path) {
		s.path = path;
		s.sheet = '';
		s.cell = [0, 0];
	}
	remember(path);
}

// What a dashboard's wire gives a Spreadsheet editor
// (docs/editors/dashboard/placements.md#area-widgets).
opensContent('spreadsheet', 'file', (s, v) => sheetIn(s as SheetSpace, String(v)));

/** Open a spreadsheet in a Spreadsheet editor of this workspace, or one opened as Preferences
    says (docs/editors/window/editor-types.md#opening-editors). */
export async function openSpreadsheet(path: string): Promise<void> {
	const target = await editorArea('spreadsheet');
	if (target) showIn(target, path);
}

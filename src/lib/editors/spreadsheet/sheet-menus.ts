/* The Spreadsheet editor's Edit and Sheet menus, and what right-clicking the cells, a heading or a
   sheet's tab offers (docs/editors/spreadsheet.md#editing), each item one of `sheet-edits.ts`'s
   or `sheet-clipboard.ts`'s changes. What a file's format can't have changed is greyed, saying
   why. */

import { report } from '#lib/app/engine.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { canReadClipboard } from '#lib/utils/clipboard.ts';
import { copy, cut, paste } from './sheet-clipboard.ts';
import { quickSort, resetFilter, sorts, toggleFilter } from './sheet-data.ts';
import { changes, clear, deleteLines, deleteSheet, insertable, insertLines, insertSheet, shifts } from './sheet-edits.ts';
import { askCsv } from './sheet-files.ts';
import type { SheetView } from './sheet-view.svelte.ts';

const READ_ONLY = () => tip('JIG changes XLSX, XLSM and ODS files; this one is shown as it is');
const NO_SHIFTS = () => tip('JIG inserts and deletes rows and columns in XLSX and XLSM files');
const NO_SORTS = () => tip('JIG sorts and filters XLSX and XLSM files');

/** Paste from the menu, the clipboard read where the browser lets a page read it. */
async function pasteHere(view: SheetView): Promise<void> {
	try {
		await paste(view, await navigator.clipboard.readText());
	} catch {
		report('info', rpt('The browser didn’t let JIG read the clipboard: press Ctrl+V instead.'), {}, 3000);
	}
}

/** Start editing the selected cell, its contents as written (F2). */
export function editCell(view: SheetView): void {
	const [r, c] = view.space.cell;
	const v = view.value(r, c);
	const text = view.formula(r, c) ?? (v === null ? '' : typeof v === 'boolean' ? (v ? 'TRUE' : 'FALSE') : String(v));
	view.editing = { r, c, text, replacing: false };
}

export function editItems(view: SheetView): MenuButtonItem[] {
	const off = !changes(view.space.path);
	const description = off ? READ_ONLY() : undefined;
	return [
		{ id: 'cut', label: t('Cut'), icon: 'lucide:scissors', keys: t('Ctrl+X', null, 'key'), disabled: off, description, onclick: () => void cut(view) },
		{ id: 'copy', label: t('Copy'), icon: 'lucide:copy', keys: t('Ctrl+C', null, 'key'), onclick: () => void copy(view) },
		{ id: 'paste', label: t('Paste'), icon: 'lucide:clipboard-paste', keys: t('Ctrl+V', null, 'key'), disabled: off || !canReadClipboard(), description, onclick: () => void pasteHere(view) },
		{ id: 'clear', label: t('Delete Contents'), icon: 'lucide:eraser', keys: t('Delete', null, 'key'), separator: true, disabled: off, description, onclick: () => void clear(view) },
		{ id: 'edit', label: t('Edit Cell'), icon: 'lucide:text-cursor-input', keys: t('F2', null, 'key'), disabled: off, description, onclick: () => editCell(view) },
		{ id: 'all', label: t('Select All'), keys: t('Ctrl+A', null, 'key'), separator: true, onclick: () => view.selectAll() }
	];
}

/** Insert and delete the selection's rows, or columns. */
export function lineItems(view: SheetView, of: 'row' | 'column'): MenuButtonItem[] {
	const off = !shifts(view.space.path);
	const description = off ? NO_SHIFTS() : undefined;
	const lines = (id: string, label: string, icon: string, onclick: () => unknown): MenuButtonItem => ({ id, label, icon, disabled: off, description, onclick: () => void onclick() });
	// Inserting as many rows as there are, or columns, would push every cell off the sheet.
	const full = !off && !insertable(view, of);
	const insert = (id: string, label: string, icon: string, after: boolean): MenuButtonItem => ({
		...lines(id, label, icon, () => insertLines(view, of, after)),
		...(full && { disabled: true, description: of === 'row' ? tip('Every row is selected: select fewer to insert as many') : tip('Every column is selected: select fewer to insert as many') })
	});
	return of === 'row'
		? [
				insert('rows-above', t('Insert Rows Above'), 'lucide:between-horizontal-start', false),
				insert('rows-below', t('Insert Rows Below'), 'lucide:between-horizontal-end', true),
				lines('rows-delete', t('Delete Rows'), 'lucide:trash-2', () => deleteLines(view, 'row'))
			]
		: [
				insert('columns-before', t('Insert Columns Before'), 'lucide:between-vertical-start', false),
				insert('columns-after', t('Insert Columns After'), 'lucide:between-vertical-end', true),
				lines('columns-delete', t('Delete Columns'), 'lucide:trash-2', () => deleteLines(view, 'column'))
			];
}

export function sheetItems(view: SheetView): MenuButtonItem[] {
	const off = !changes(view.space.path);
	const description = off ? READ_ONLY() : undefined;
	return [
		{ id: 'sheet-insert', label: t('Insert Sheet'), icon: 'lucide:plus', disabled: off || !view.meta, description, onclick: () => void insertSheet(view) },
		{ id: 'sheet-delete', label: t('Delete Sheet'), icon: 'lucide:trash-2', disabled: off || !view.meta, description, onclick: () => void deleteSheet(view) },
		{ id: 'sheet-csv', label: t('Insert Sheet from CSV…'), icon: 'lucide:file-input', disabled: off || !view.meta, description, onclick: () => askCsv(view) }
	];
}

/** The Data menu: sorting and the AutoFilter, as Calc's. */
export function dataItems(view: SheetView): MenuButtonItem[] {
	const off = !sorts(view.space.path) || !view.meta;
	const description = off ? NO_SORTS() : undefined;
	const f = view.meta?.filter;
	return [
		{ id: 'sort-up', label: t('Sort Ascending'), icon: 'lucide:arrow-down-a-z', disabled: off, description, onclick: () => void quickSort(view, false) },
		{ id: 'sort-down', label: t('Sort Descending'), icon: 'lucide:arrow-down-z-a', disabled: off, description, onclick: () => void quickSort(view, true) },
		{ id: 'sort', label: t('Sort…'), icon: 'lucide:arrow-down-wide-narrow', disabled: off, description, onclick: () => (view.dialog = { kind: 'sort' }) },
		{ id: 'filter', label: t('AutoFilter'), icon: 'lucide:filter', keys: t('Ctrl+Shift+L', null, 'key'), checked: !!f, separator: true, disabled: off, description, onclick: () => void toggleFilter(view) },
		{ id: 'filter-reset', label: t('Reset Filter'), icon: 'lucide:filter-x', disabled: off || !f || !Object.keys(f.columns).length, description, onclick: () => void resetFilter(view) }
	];
}

/** What right-clicking a cell offers: the clipboard's, then the rows' and columns'. */
export function cellItems(view: SheetView): MenuButtonItem[] {
	const [rows, columns] = [lineItems(view, 'row'), lineItems(view, 'column')];
	return [...editItems(view).slice(0, 4), { ...rows[0], separator: true }, rows[2], { ...columns[0], separator: true }, columns[2]];
}

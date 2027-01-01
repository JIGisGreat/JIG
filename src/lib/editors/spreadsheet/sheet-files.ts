/* The Spreadsheet editor's files (docs/editors/spreadsheet.md#layout): Open…, New… and Save a
   Copy… through the file dialog, and the CSV that Insert Sheet from CSV… brings in. */

import { report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { chooseFile } from '../files/file-dialog.svelte.ts';
import { baseName, copyFile, failed, parent } from '../files/files.svelte.ts';
import { newSpreadsheet } from './sheet-edits.ts';
import type { SheetView } from './sheet-view.svelte.ts';
import { showIn, SPREADSHEET_TYPES } from './sheets.svelte.ts';

const EXTENSIONS = SPREADSHEET_TYPES.map((x) => `.${x}`);
/** What Insert Sheet from CSV… offers: comma- and tab-separated text. */
const CSV_EXTENSIONS = ['.csv', '.tsv', '.tab', '.txt'];

const start = (view: SheetView) => (view.space.path && parent(view.space.path)) || undefined;

export function askOpen(view: SheetView): void {
	chooseFile({
		title: t('Open Spreadsheet'),
		action: t('Open'),
		action_icon: 'lucide:folder-open',
		mode: 'open',
		extensions: EXTENSIONS,
		start: start(view),
		onpick: (path) => showIn(view.area, path)
	});
}

/** New Spreadsheet: an empty workbook where the file dialog says, shown once it's made. */
export function askNew(view: SheetView): void {
	chooseFile({
		title: t('New Spreadsheet'),
		action: t('Create'),
		action_icon: 'lucide:plus',
		mode: 'save',
		name: 'spreadsheet.xlsx',
		extensions: ['.xlsx', '.ods'],
		extension: '.xlsx',
		start: start(view),
		onpick: async (path) => {
			const made = await newSpreadsheet(path);
			if (made) showIn(view.area, made);
		}
	});
}

/** Save As a Copy: the file copied where the dialog says; this one stays shown. */
export function askCopy(view: SheetView): void {
	const path = view.space.path;
	if (!path) return;
	chooseFile({
		title: t('Save a Copy of “{name}”', { name: baseName(path) }),
		action: t('Save'),
		action_icon: 'lucide:save-all',
		mode: 'save',
		extensions: [`.${path.split('.').pop()?.toLowerCase() ?? ''}`],
		name: baseName(path),
		start: parent(path) || undefined,
		onpick: async (to) => {
			try {
				await copyFile(path, parent(to) ?? '', baseName(to));
				report('info', rpt('Saved a copy as {name}.', { name: baseName(to) }), {}, 3000);
			} catch (e) {
				failed(e, (error) => rpt("Couldn't save a copy: {error}", { error }));
			}
		}
	});
}

/** Insert Sheet from CSV…: the CSV picked, then its choices asked (`CsvDialog.svelte`). */
export function askCsv(view: SheetView): void {
	chooseFile({
		title: t('Insert Sheet from CSV'),
		action: t('Choose'),
		action_icon: 'lucide:file-input',
		mode: 'open',
		extensions: CSV_EXTENSIONS,
		start: start(view),
		onpick: (path) => {
			view.dialog = { kind: 'csv', path };
		}
	});
}

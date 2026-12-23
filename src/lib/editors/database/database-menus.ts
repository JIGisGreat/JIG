/* The Database editor's menus and keys: Table, Record (and a record's right-click), View with its
   Columns, and the area's shortcuts, for one DatabaseView. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { columnItems as listColumnItems } from '#lib/app/list-view.ts';
import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import type { DatabaseView } from './database-view.svelte.ts';
import { database, exportDatabase, getRecord, importDatabase, loadDatabase, type DbRecord } from './database.svelte.ts';

function export_db() {
	chooseFile({
		title: t('Export Database'), action: t('Export'), action_icon: 'lucide:upload', mode: 'save',
		name: 'database.surql', extensions: ['.surql'], extension: '.surql',
		onpick: (path) => void exportDatabase(path)
	});
}

function import_db() {
	chooseFile({
		title: t('Import Database'), action: t('Import'), action_icon: 'lucide:download', mode: 'open', extensions: ['.surql'],
		onpick: (path) => void importDatabase(path)
	});
}

/** The Table menu; `newTable` opens the tables' panel's new name. */
export function tableMenu(dv: DatabaseView, newTable: () => void): MenuButtonItem[] {
	const { space, ready, readonly, table_info } = dv;
	return [
		{ id: 'new', label: t('New Table'), icon: 'lucide:plus', disabled: !ready || onWall(), onclick: newTable },
		{
			id: 'delete', label: t('Delete Table'), icon: 'lucide:trash-2', disabled: !ready || readonly || !space.table,
			description: table_info?.count ? tip(['With its {n} record', 'With its {n} records'], { n: table_info.count }) : undefined,
			onclick: () => (dv.confirm_table = space.table)
		},
		{ id: 'export', label: t('Export Database…'), icon: 'lucide:upload', separator: true, disabled: !ready, description: tip('The user database, as SurrealQL'), onclick: export_db },
		{ id: 'import', label: t('Import Database…'), icon: 'lucide:download', disabled: !ready || onWall(), description: tip('Run a .surql file, all or nothing; one that does more than add tables and records asks first'), onclick: import_db }
	];
}

function record_items(dv: DatabaseView, r: DbRecord | undefined): MenuButtonItem[] {
	const { readonly } = dv;
	return [
		{ id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy-plus', keys: t('Ctrl D', null, 'key'), disabled: !r || readonly, onclick: () => void dv.duplicate(r) },
		{ id: 'copy', label: t('Copy ID'), icon: 'lucide:copy', disabled: !r, onclick: () => r && void navigator.clipboard.writeText(r.id) },
		{ id: 'relate', label: t('Relate…'), icon: 'lucide:link', disabled: !r || readonly, description: tip('An edge from this record to another, or to it'), onclick: () => r && (dv.relating = r.id) },
		{ id: 'graph', label: t('Show in Graph'), icon: 'lucide:waypoints', disabled: !r || dv.space.mode === 'graph', description: tip('The record and those its edges reach'), onclick: () => r && dv.graphFrom(r.id) },
		{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, disabled: !r || readonly, onclick: () => dv.remove(r) }
	];
}

/** What's done to several records selected. */
const several_items = (dv: DatabaseView): MenuButtonItem[] => [
	{ id: 'copy', label: t('Copy IDs'), icon: 'lucide:copy', onclick: () => void navigator.clipboard.writeText(dv.chosenRecords.map((r) => r.id).join('\n')) },
	{ id: 'delete', label: t(['Delete {n} Record', 'Delete {n} Records'], { n: dv.chosenRecords.length }), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, disabled: dv.readonly, onclick: () => dv.removeMany() }
];

export const recordMenu = (dv: DatabaseView): MenuButtonItem[] => [
	{ id: 'new', label: t('New Record'), icon: 'lucide:plus', disabled: !dv.space.table || dv.readonly || !dv.ready, onclick: () => void dv.newRecord() },
	...(dv.pk.many ? several_items(dv) : record_items(dv, dv.selected)).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
];

/** A record's right-click: its own items, or every selected one's while several are. */
export function recordContext(dv: DatabaseView, r: DbRecord, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	dv.pk.under(r.id);
	if (dv.pk.many) openContextMenu(e.clientX, e.clientY, several_items(dv), t(['{n} record', '{n} records'], { n: dv.chosenRecords.length }));
	else openContextMenu(e.clientX, e.clientY, record_items(dv, r), r.id);
}

/** A Graph view's point's right-click: its record's items, the record read whole first, as the
    Graph has it brief. */
export async function pointContext(dv: DatabaseView, id: string, e: MouseEvent): Promise<void> {
	e.preventDefault();
	e.stopPropagation();
	const [x, y] = [e.clientX, e.clientY];
	const r = await getRecord(id, dv.space.database).catch(() => null);
	if (r) openContextMenu(x, y, record_items(dv, r), id);
}

/** Which columns show (Blender's Spreadsheet lets the columns shown be chosen), and their widths
    back to fitting what they hold. The View menu's Columns, and a heading's right-click. */
export function columnItems(dv: DatabaseView): MenuButtonItem[] {
	const { all_columns, space, table_id, widths } = dv;
	return listColumnItems(
		all_columns.filter((c) => c !== 'id').map((c) => ({ key: c, label: c })),
		dv.hidden,
		(h) => (space.hidden = { ...space.hidden, [table_id]: h }),
		{
			always: all_columns.includes('id') ? { key: 'id', label: 'id' } : null,
			extra: [{ id: 'fit', label: t('Fit Column Widths'), description: tip('Each column as wide as what it holds again'), disabled: !Object.keys(widths).length, onclick: () => (space.widths = { ...space.widths, [table_id]: {} }) }]
		}
	);
}

export function viewMenu(dv: DatabaseView): MenuButtonItem[] {
	const { space } = dv;
	return [
		{ id: 'tables', label: t('Tables'), keys: t('T', null, 'key'), checked: space.tables, onclick: () => (space.tables = !space.tables) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
		{ id: 'records', label: t('Records'), icon: 'lucide:table-2', separator: true, checked: space.mode === 'records', onclick: () => dv.setMode('records') },
		{ id: 'query', label: t('Query'), icon: 'lucide:square-code', checked: space.mode === 'query', onclick: () => dv.setMode('query') },
		{ id: 'graph', label: t('Graph'), icon: 'lucide:waypoints', checked: space.mode === 'graph', onclick: () => dv.setMode('graph') },
		{ id: 'columns', label: t('Columns'), icon: 'lucide:columns-3', separator: true, disabled: space.mode !== 'records' || !dv.all_columns.length, children: columnItems(dv) },
		{ id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', separator: true, onclick: () => { database.changes++; void loadDatabase(); } },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(dv.area.id) }
	];
}

// ── Keys ─────────────────────────────────────────────────────────────────

export function keydown(dv: DatabaseView, e: KeyboardEvent): void {
	if (layout.hovered !== dv.area.id || typing(e) || e.metaKey) return;
	const { space, selected, records } = dv;
	const key = e.key.toLowerCase();
	if (e.altKey) {
		if (key !== 'a' || e.ctrlKey || space.mode !== 'records') return;
		dv.pk.selectAll(false);
	} else if (e.ctrlKey) {
		if (key === 'd' && space.mode === 'records' && selected) void dv.duplicate(selected);
		else return;
	} else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
	else if (key === 't' && !e.shiftKey) space.tables = !space.tables;
	else if (space.mode !== 'records') return;
	else if (key === 'a' && !e.shiftKey) dv.pk.selectAll(true);
	else if ((key === 'x' || key === 'delete') && dv.pk.many) dv.removeMany();
	else if ((key === 'x' || key === 'delete') && selected) dv.remove(selected);
	else if ((key === 'arrowdown' || key === 'arrowup') && records.length) {
		const i = records.findIndex((r) => r.id === space.selected);
		dv.pk.clear();
		const next = records[Math.min(records.length - 1, Math.max(0, i < 0 ? 0 : i + (key === 'arrowdown' ? 1 : -1)))];
		space.selected = next.id;
	} else return;
	e.preventDefault();
}

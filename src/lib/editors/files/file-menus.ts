/* The File Browser's menus and keys: right-click on a file or the folder, the header's View menu
   and its Columns, and the area's shortcuts, for one Browser. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { PopupMenuItem } from '#lib/components/PopupMenu.svelte';
import { areaMenu } from '#lib/app/area-menu.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { toggleVoiceNote, voiceNote } from '#lib/app/voice-note.svelte.ts';
import { filtersItem, setView } from '#lib/app/interface.svelte.ts';
import { columnItems as listColumnItems, fitItem, sortItems } from '#lib/app/list-view.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { COLUMNS, type Browser } from './browser.svelte.ts';
import { compressing } from './compressing.ts';
import {
	askDelete, compressTo, copy, copyPath, extractAll, newFolder, paste, startRename
} from './file-ops.ts';
import { archiveFormats, clipboard, isArchive, isEncrypted, isText, opener, toggleBookmark, type FileEntry } from './files.svelte.ts';
import { canEditAsMarkdown } from '../document/as-markdown.ts';
import { editAsMarkdown } from '../document/edit-markdown.svelte.ts';

/** What a wall display's File Browser offers, which only browses
    (docs/editors/dashboard/wall-display.md#editors-on-a-wall). */
const BROWSING = new Set(['open', 'bookmark', 'copy', 'copy_path']);

export function menuItems(b: Browser, entry: FileEntry | null): PopupMenuItem[] {
	const items = all_items(b, entry);
	// A text file would open in a Text Editor, which a wall display doesn't have.
	const text = !!entry && entry.kind !== 'folder' && isText(entry);
	return onWall() ? items.filter((i) => BROWSING.has(i.id) && !(i.id === 'open' && text)).map((i, n) => ({ ...i, separator: n > 0 && i.separator })) : items;
}

function all_items(b: Browser, entry: FileEntry | null): PopupMenuItem[] {
	const one = entry && b.space.selected.length <= 1;
	const items: PopupMenuItem[] = [];
	if (entry) {
		items.push({ id: 'open', label: entry.kind === 'folder' ? t('Open Folder') : isText(entry) ? t('Open in Text Editor') : t('Show'), icon: entry.kind === 'folder' ? 'lucide:folder-open' : 'lucide:file-text' });
		if (entry.kind === 'folder') {
			const marked = layout.places.bookmarks.includes(entry.path);
			items.push({ id: 'bookmark', label: marked ? t('Remove Bookmark') : t('Add Bookmark'), icon: 'lucide:bookmark' });
		}
		if (!b.dialog && canEditAsMarkdown(entry.path)) items.push({ id: 'markdown', label: t('Edit as Markdown'), icon: 'lucide:file-pen-line', disabled: !one });
		items.push(
			{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', keys: t('F2', null, 'key'), disabled: !one, separator: true },
			{ id: 'copy', label: t('Copy'), icon: 'lucide:copy', keys: t('Ctrl+C', null, 'key') },
			{ id: 'cut', label: t('Cut'), icon: 'lucide:scissors', keys: t('Ctrl+X', null, 'key') }
		);
	}
	items.push(
		{ id: 'paste', label: clipboard.paths.length ? t(['Paste {n} Item', 'Paste {n} Items'], { n: clipboard.paths.length }) : t('Paste'), icon: 'lucide:clipboard-paste', keys: t('Ctrl+V', null, 'key'), disabled: !clipboard.paths.length, separator: !entry },
		{ id: 'new_folder', label: t('New Folder'), icon: 'lucide:folder-plus', keys: t('I', null, 'key') },
		{ id: 'copy_path', label: t('Copy Path'), icon: 'lucide:link', separator: true }
	);
	if (entry && !b.dialog) {
		const archives = b.selected_entries.filter((e) => e.kind === 'file' && isArchive(e.name));
		// What Compress takes, counted in its label as it's compressed.
		const compressed = compressing(b.selected_entries, entry);
		items.push({
			id: 'compress', label: compressed.length === 1 ? t('Compress') : t(['Compress {n} Item', 'Compress {n} Items'], { n: compressed.length }), icon: 'lucide:file-archive', separator: true,
			children: archiveFormats.formats.map((f) => ({ id: `compress:${f.id}`, label: t.engine(f.label) }))
		});
		if (archives.length) items.push({ id: 'extract', label: archives.length > 1 ? t(['Extract {n} Item', 'Extract {n} Items'], { n: archives.length }) : t('Extract'), icon: 'lucide:package-open' });
		items.push({ id: 'encrypt', label: t('Encrypt…'), icon: 'lucide:lock', disabled: !one });
		if (entry.kind === 'file' && isEncrypted(entry.name)) items.push({ id: 'decrypt', label: t('Decrypt…'), icon: 'lucide:lock-open', disabled: !one });
	}
	// Into the window's project and its collections (docs/library/projects.md#collections).
	if (entry && !b.dialog) items.push(...collectionItems([], b.selected_entries.map((e) => e.path)));
	if (!b.dialog && !entry) items.push({ id: 'voice_note', label: voiceNote.phase === 'recording' ? t('Stop and Save the Voice Note') : t('Record Voice Note'), icon: 'lucide:mic', separator: true, disabled: voiceNote.phase === 'starting' || voiceNote.phase === 'saving' });
	if (!b.dialog && (!entry || entry.kind === 'folder')) items.push({ id: 'terminal', label: t('Open Terminal Here'), icon: 'lucide:square-terminal', separator: !!entry });
	if (entry) {
		items.push(
			{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true },
			{ id: 'delete_for_good', label: t('Delete Permanently'), icon: 'lucide:trash', keys: t('Shift+Delete', null, 'key') }
		);
	}
	return items;
}

export function pickItem(b: Browser, item: PopupMenuItem): void {
	const entry = b.menu?.entry ?? null;
	switch (item.id) {
		case 'open': if (entry) b.open(entry); break;
		case 'markdown': void editAsMarkdown(entry?.path); break;
		case 'bookmark': if (entry) toggleBookmark(entry.path); break;
		case 'rename': startRename(b, entry); break;
		case 'copy': copy(b, false); break;
		case 'cut': copy(b, true); break;
		case 'paste': void paste(b); break;
		case 'new_folder': void newFolder(b); break;
		case 'copy_path': void copyPath(b, entry); break;
		case 'voice_note': void toggleVoiceNote(b.folder?.path); break;
		case 'terminal': void opener.terminal?.(entry?.path ?? b.space.path ?? ''); break;
		case 'delete': void askDelete(b); break;
		case 'delete_for_good': void askDelete(b, true); break;
		case 'extract': void extractAll(b, b.selected_entries.filter((e) => e.kind === 'file' && isArchive(e.name)).map((e) => e.path)); break;
		case 'encrypt': if (entry) b.secret = { mode: 'encrypt', path: entry.path }; break;
		case 'decrypt': if (entry) b.secret = { mode: 'decrypt', path: entry.path }; break;
		default:
			if (entry && item.id.startsWith('compress:')) void compressTo(b, compressing(b.selected_entries, entry), item.id.slice('compress:'.length));
			// Add To's and Remove From's, which do their own.
			else (item as MenuButtonItem).onclick?.();
	}
}

/** Which columns show, as the Database's do: the View menu's Columns, and a heading's
    right-click. */
export const columnItems = (b: Browser): MenuButtonItem[] =>
	listColumnItems(COLUMNS, b.space.columns_hidden, (hidden) => { b.space.columns_hidden = hidden; }, {
		extra: [fitItem(() => b.list && b.resize(b.list.fitWidths()))]
	});

export function viewItems(b: Browser): MenuButtonItem[] {
	const { area, space, view } = b;
	return [
		{ id: 'list', label: t('List'), icon: 'lucide:list', checked: view.display === 'list', onclick: () => setView(area, 'display', 'list') },
		{ id: 'tree', label: t('Tree'), icon: 'lucide:list-tree', checked: b.tree, onclick: () => setView(area, 'display', 'tree') },
		{ id: 'grid', label: t('Thumbnails'), icon: 'lucide:layout-grid', checked: view.display === 'grid', onclick: () => setView(area, 'display', 'grid') },
		{ id: 'sort', label: t('Sort By'), separator: true, children: sortItems(area, b.sort) },
		{ id: 'columns', label: t('Columns'), icon: 'lucide:columns-3', disabled: view.display === 'grid', children: columnItems(b) },
		{ id: 'hidden', label: t('Hidden Files'), keys: t('H', null, 'key'), separator: true, checked: b.hidden, onclick: () => setView(area, 'hidden', !b.hidden) },
		filtersItem(area),
		{ id: 'places', label: t('Places'), keys: t('T', null, 'key'), separator: true, checked: b.places, onclick: () => (b.places = !b.places) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: b.sidebar, onclick: () => (b.sidebar = !b.sidebar) },
		{ id: 'refresh', label: t('Refresh'), keys: t('R', null, 'key'), separator: true, onclick: () => void b.load() },
		...(b.dialog ? [] : [{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }])
	];
}

// ── Keys ─────────────────────────────────────────────────────────────────

export function keydown(b: Browser, e: KeyboardEvent): void {
	if (layout.hovered !== b.area.id || typing(e) || b.renaming || b.confirm_delete || b.confirm_replace || b.secret || b.menu) return;
	// Showing the trash (docs/editors/file-browser/trash.md#in-the-file-browser).
	if (b.space.trash && !b.dialog) {
		if (b.trash.keydown(e)) e.preventDefault();
		return;
	}
	const { space, active } = b;
	const key = e.key.toLowerCase();
	const mod = e.ctrlKey || e.metaKey;
	let handled = true;
	if (mod && !e.shiftKey && !e.altKey && key === 'c') copy(b, false);
	else if (mod && !e.shiftKey && !e.altKey && key === 'x') copy(b, true);
	else if (mod && !e.shiftKey && !e.altKey && key === 'v') void paste(b);
	else if (e.altKey && e.key === 'ArrowLeft') b.back();
	else if (e.altKey && e.key === 'ArrowRight') b.forward();
	else if (e.altKey && e.key === 'ArrowUp') b.up();
	else if (e.altKey && !mod && key === 'a') space.selected = [];
	else if (mod || e.altKey) handled = false;
	else if (e.key === 'Backspace') b.up();
	else if (e.key === 'F2') startRename(b);
	else if (e.key === 'Delete' && e.shiftKey) void askDelete(b, true);
	else if (e.key === 'Delete' || key === 'x') void askDelete(b);
	else if (e.key === 'Enter' && active) b.open(active);
	else if (e.key === 'Enter' && b.dialog) void b.confirm();
	else if (key === 'a') space.selected = b.shown.map((x) => x.path);
	else if (key === 'i') void newFolder(b);
	else if (key === 'h') setView(b.area, 'hidden', !b.hidden);
	else if (key === 'r') void b.load();
	else if (key === 't') b.places = !b.places;
	else if (key === 'n') b.sidebar = !b.sidebar;
	else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') move_selection(b, e.key === 'ArrowDown' ? 1 : -1);
	else if (b.tree && active && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) step_in_tree(b, active, e.key === 'ArrowRight');
	else handled = false;
	if (handled) e.preventDefault();
}

function move_selection(b: Browser, by: number) {
	const { shown, active } = b;
	if (!shown.length) return;
	const at = active ? shown.findIndex((x) => x.path === active.path) : -1;
	b.reveal(shown[Math.max(0, Math.min(shown.length - 1, at < 0 ? 0 : at + by))].path);
}

/** Right opens a folder, then goes into it; Left closes one, then goes to the folder holding it. */
function step_in_tree(b: Browser, entry: FileEntry, right: boolean) {
	const { shown, rows } = b;
	const at = shown.indexOf(entry);
	const depth = rows[at]?.depth ?? 0;
	const opened = b.is_open(entry.path);
	let next: FileEntry | undefined;
	if (right && entry.kind === 'folder') {
		if (!opened) b.toggle(entry.path, true);
		else if (rows[at + 1]?.depth === depth + 1) next = shown[at + 1];
	} else if (!right) {
		if (opened) b.toggle(entry.path, false);
		else if (depth > 0) next = shown.findLast((x, i) => i < at && rows[i].depth === depth - 1);
	}
	if (next) b.reveal(next.path);
}

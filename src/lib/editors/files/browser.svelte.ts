/* One File Browser's state (docs/editors/file-browser/README.md): the folder listed and the folders
   open in the Tree display, going between folders, what's shown and selected, and, as a file
   dialog, the name being picked. FileBrowser.svelte makes one per area; what changes files is in
   `file-ops.ts`, the menus and keys in `file-menus.ts`. */

import { tick } from 'svelte';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import type ListView from '#lib/components/ListView.svelte';
import type { ListColumn } from '#lib/components/ListView.svelte';
import { keepWidths, sizedColumns, thumbnailSize } from '#lib/app/list-view.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { viewFor } from '#lib/app/interface.svelte.ts';
import { onPhone } from '#lib/app/phone/phone.svelte.ts';
import { pick as pickOne } from '#lib/app/select-many.ts';
import { coalesced } from '#lib/utils/coalesced.ts';
import type { FileDialogRequest } from './file-dialog.svelte.ts';
import { fileRows } from './file-rows.ts';
import { loadFolder, readWhole } from './folder-pages.ts';
import { isSpreadsheet, openSpreadsheet } from '../spreadsheet/sheets.svelte.ts';
import {
	clipboard, isImage, isText, join, loadArchiveFormats, openInTextEditor, parent, places, sep, sniffText, unsniffed, type FileEntry
} from './files.svelte.ts';
import { isDocument, openDocument } from '../document/documents.svelte.ts';
import { isPicturePath, openImage } from '../image/image-space.svelte.ts';
import { isMediaPath, openVideo } from '../video/video-space.svelte.ts';
import { isSequencePath, openSequence } from '../sequencer/sequencer-space.svelte.ts';
import { isPdf } from './pdf-view.ts';
import { TrashView } from './trash-view.svelte.ts';
import { isGeometryPath, openViewable } from '../view3d/view3d-space.svelte.ts';

export type Sort = 'name' | 'modified' | 'size' | 'type';

/** The list's columns after the name, in order, with their widths. */
export type Column = 'type' | 'size' | 'modified';
export const COLUMNS: (ListColumn & { key: Column })[] = [
	{ key: 'type', get label() { return t('Type'); }, width: '4.5rem' },
	{ key: 'size', get label() { return t('Size'); }, width: '5rem', align: 'right' },
	{ key: 'modified', get label() { return t('Modified'); }, width: '7.5rem', align: 'right' }
];

export interface FileSpace extends Record<string, unknown> {
	/** The folder shown. Null: the files folder. */
	path:     string | null;
	back:     string[];
	forward:  string[];
	show:     'all' | 'files' | 'folders';
	query:    string;
	places:   boolean;
	sidebar:  boolean;
	selected: string[];
	/** The list's columns hidden; the name always shows. */
	columns_hidden: Column[];
	/** The list's columns' widths, at Resolution Scale 1; the rest at their own. */
	column_widths?: Partial<Record<Column, number>>;
	/** The folders open in the Tree display. */
	open?:    string[];
	/** Showing JIG's trash rather than the folder (`trash-view.svelte.ts`). */
	trash?:   boolean;
}

export type Row = { entry: FileEntry; depth: number };

/** A question before replacing what's there. */
export type Ask = { title: string; description: string };

interface Props {
	/** Shown as a file dialog for this request. */
	dialog?: FileDialogRequest;
	/** The dialog is done, picked or cancelled. */
	ondone?: () => void;
}

/** Whether `path` is somewhere inside `folder`. */
const within = (path: string, folder: string) => path.startsWith(folder.endsWith(sep(folder)) ? folder : folder + sep(folder));

export class Browser {
	readonly #area: AreaLeaf;
	/** The component's props, read when used: what reads `dialog` follows it. */
	readonly #props: () => Props;
	readonly #space: FileSpace;

	/** The area's state for the File Browser, kept with the layout. */
	get space(): FileSpace {
		return this.#space;
	}

	/** Never changes: Area.svelte remakes its editor per area. */
	get area(): AreaLeaf {
		return this.#area;
	}

	get dialog(): FileDialogRequest | undefined {
		return this.#props().dialog;
	}

	/* Places (T) and the sidebar (N). On a phone each covers the list, so there they start closed
	   and are this browser's own, leaving the area's for the desktop
	   (docs/editors/file-browser/file-dialog.md#on-a-phone). */
	#on_phone = $state({ places: false, sidebar: false });

	get places(): boolean { return onPhone() ? this.#on_phone.places : this.space.places; }
	set places(shown: boolean) { if (onPhone()) this.#on_phone.places = shown; else this.space.places = shown; }
	get sidebar(): boolean { return onPhone() ? this.#on_phone.sidebar : this.space.sidebar; }
	set sidebar(shown: boolean) { if (onPhone()) this.#on_phone.sidebar = shown; else this.space.sidebar = shown; }

	// Its view options (docs/editors/window/toolbar-and-sidebar.md#view-options); hidden alone, since
	// changing it lists the folder again.
	view = $derived(viewFor(this.area));
	/* Thumbnails' size, in pixels at Resolution Scale 1; at 32 or less each is a row, its icon
	   beside its name. */
	thumb = $derived(thumbnailSize(this.area));
	thumb_icon = $derived(`${this.thumb <= 32 ? this.thumb / 16 : this.thumb / 32}rem`);
	hidden = $derived(!!this.view.hidden);
	sort = $derived(this.view.sort as Sort);
	tree = $derived(this.view.display === 'tree');
	open_folders = $derived(this.space.open ?? []);
	columns = $derived(sizedColumns(COLUMNS.filter((c) => !this.space.columns_hidden.includes(c.key)), this.space.column_widths));
	list = $state<ListView<Row>>();

	folder = $state<FileEntry | null>(null);
	entries = $state.raw<FileEntry[]>([]);
	/** How many entries the folder has, read or not. */
	total = $state(0);
	error = $state<string | null>(null);
	loading = $state(false);
	/** What each folder open in the tree holds, once listed. */
	inside = $state.raw(new Map<string, FileEntry[]>());
	files_folder = $state('');
	/** The latest listing asked for; an answer to an earlier one is dropped. */
	request = 0;

	/** What's being renamed, and its name so far. */
	renaming = $state<string | null>(null);
	new_name = $state('');
	/** The folder a drag is over. */
	drop_target = $state<string | null>(null);
	menu = $state<{ x: number; y: number; entry: FileEntry | null } | null>(null);
	// Deleting asks first, saying how much goes; `why` it can only go `permanently`.
	confirm_delete = $state<{ paths: string[]; inside: number; permanently?: boolean; why?: string } | null>(null);
	trash = new TrashView(this);
	/* A name that's taken asks whether to replace it, as copying onto one does in other file
	   managers, and then runs again with Overwrite. */
	confirm_replace = $state<(Ask & { run: () => Promise<void> }) | null>(null);
	/** The passphrase's dialog, for Encrypt and Decrypt. */
	secret = $state<{ mode: 'encrypt' | 'decrypt'; path: string } | null>(null);
	/** As a file dialog, the name typed in its bar. */
	file_name = $state('');

	constructor(area: AreaLeaf, props: () => Props) {
		this.#area = area;
		this.#props = props;
		this.#space = area_space<FileSpace>(this.area, 'files', () => ({
			path: null, back: [], forward: [], show: 'all', query: '', places: true, sidebar: true, selected: [], columns_hidden: []
		}));
		this.file_name = this.dialog?.name ?? '';
		void loadArchiveFormats();
		void places().then((p) => {
			this.files_folder = p.files;
			this.space.path ??= p.files;
		}).catch(() => undefined);
		// As a file dialog, opened where the request says, with the last folder used a step back.
		if (this.dialog?.start) this.go(this.dialog.start);
	}

	// ── Loading ──────────────────────────────────────────────────────────────

	/** Lists the folder shown (`folder-pages.ts`' `loadFolder`): resolves once what it shows is
	    listed. */
	load(): Promise<void> {
		return loadFolder(this);
	}

	/** Lists the folder again for a change heard, one listing at a time and one more after it,
	    rather than one per change: thousands of files saved into it asked for thousands (QA-160). */
	relist = coalesced(() => this.load());

	/** Whether the rest of the folder is still being read, after its first page. */
	reading = $derived(this.entries.length < this.total && !this.error);

	// ── The tree ─────────────────────────────────────────────────────────────

	is_open(path: string): boolean {
		return this.open_folders.includes(path);
	}

	/** What the folders open inside `under` hold; one that can't be listed is left closed. */
	async list_open(under: string): Promise<Map<string, FileEntry[]>> {
		const open = this.open_folders.filter((p) => within(p, under));
		const lists = await Promise.all(open.map((p) => readWhole(p, this.hidden).then((r) => [p, r.entries] as const, () => null)));
		return new Map(lists.filter((l) => !!l));
	}

	async listInside(path: string): Promise<void> {
		const res = await readWhole(path, this.hidden).catch(() => null);
		if (!this.is_open(path)) return;
		const next = new Map(this.inside);
		if (res) next.set(path, res.entries);
		else {
			// Gone, or not ours to read: closed again.
			next.delete(path);
			this.space.open = this.open_folders.filter((p) => p !== path);
		}
		this.inside = next;
	}

	/** Lists what's open in the tree, on switching to it (a load lists it too, from then on). */
	listTree(): void {
		const under = this.folder?.path;
		if (under) void this.list_open(under).then((lists) => {
			if (this.tree && this.folder?.path === under) this.inside = lists;
		});
	}

	/** Opens or closes a folder in the tree. It shows what it holds once that's listed. */
	toggle(path: string, open = !this.is_open(path)): void {
		if (open === this.is_open(path)) return;
		if (open) {
			this.space.open = [...this.open_folders.filter((p) => p !== path), path];
			void this.listInside(path);
		} else {
			this.space.open = this.open_folders.filter((p) => p !== path);
			const next = new Map(this.inside);
			next.delete(path);
			this.inside = next;
		}
	}

	// ── Navigating ───────────────────────────────────────────────────────────

	go(path: string | null): void {
		const { space } = this;
		space.trash = false;
		if (!path || path === space.path) return;
		if (space.path) space.back = [...space.back, space.path].slice(-50);
		space.forward = [];
		space.path = path;
		space.selected = [];
		this.renaming = null;
	}

	back(): void {
		const { space } = this;
		if (space.trash) return void (space.trash = false);
		const to = space.back.at(-1);
		if (!to) return;
		space.back = space.back.slice(0, -1);
		if (space.path) space.forward = [space.path, ...space.forward];
		space.path = to;
		space.selected = [];
	}

	forward(): void {
		const { space } = this;
		const [to, ...rest] = space.forward;
		if (!to) return;
		space.forward = rest;
		if (space.path) space.back = [...space.back, space.path];
		space.path = to;
		space.selected = [];
	}

	up(): void {
		this.go(this.space.path ? parent(this.space.path) : null);
	}

	// ── What's shown ─────────────────────────────────────────────────────────

	/** The rows made last (`file-rows.ts`). */
	#made = new Map<string, Row>();

	/** The rows, with how deep each is in the tree (0 outside it). */
	rows = $derived.by(() => {
		const { rows, made } = fileRows(this, this.#made);
		this.#made = made;
		return rows;
	});

	shown = $derived(this.rows.map((r) => r.entry));

	picked = $derived(new Set(this.space.selected));
	selected_entries = $derived(this.shown.filter((e) => this.picked.has(e.path)));
	active = $derived(this.selected_entries.length === 1 ? this.selected_entries[0] : null);

	at_files = $derived(!!this.files_folder && this.space.path === this.files_folder);

	/** Hidden files faded, and cut ones more, until they're pasted. */
	dim(entry: FileEntry): number | undefined {
		return clipboard.cut && clipboard.paths.includes(entry.path) ? 0.45 : entry.hidden ? 0.6 : undefined;
	}

	resize(set: Record<string, number>): void {
		this.space.column_widths = keepWidths(this.space.column_widths, set);
	}

	// ── Selecting ────────────────────────────────────────────────────────────

	anchor: string | null = null;

	click(e: MouseEvent, entry: FileEntry): void {
		const { dialog, space } = this;
		// The row takes focus, so keys go on to the list rather than a control clicked before
		// (the header's display toggle, QA-116).
		if (e.currentTarget instanceof HTMLElement) e.currentTarget.focus({ preventScroll: true });
		if (dialog && !e.shiftKey && (entry.kind !== 'folder') !== (dialog.mode === 'folder')) this.file_name = entry.name;
		({ keys: space.selected, anchor: this.anchor } = pickOne(e, entry.path, this.shown.map((x) => x.path), { keys: space.selected, anchor: this.anchor }));
	}

	/** The Thumbnails' card last brought into view, kept drawn by its paging. */
	reach = $state(-1);

	/** Selects `path` alone and scrolls it into view: the list's row by its place, since only the
	    rows in view are drawn, and a card once its page is drawn. */
	reveal(path: string): void {
		this.space.selected = [path];
		this.anchor = path;
		const at = this.shown.findIndex((e) => e.path === path);
		if (this.list) return this.list.reveal(at);
		this.reach = at;
		void tick().then(() => document.querySelector(`[data-area="${this.area.id}"] [data-path="${CSS.escape(path)}"]`)?.scrollIntoView({ block: 'nearest' }));
	}

	/** Right-click: the menu for `entry`, selected if it isn't, or for the folder. */
	openMenu(e: MouseEvent, entry: FileEntry | null): void {
		e.preventDefault();
		if (entry && !this.picked.has(entry.path)) this.space.selected = [entry.path];
		this.menu = { x: e.clientX, y: e.clientY, entry };
	}

	// ── Opening ──────────────────────────────────────────────────────────────

	open(entry: FileEntry): void {
		if (entry.kind === 'folder') this.go(entry.path);
		else if (this.dialog) {
			this.file_name = entry.name;
			void this.confirm();
		}
		else if (isSequencePath(entry.path)) void openSequence(entry.path);
		else if (isGeometryPath(entry.path)) void openViewable(entry.path);
		else if (isText(entry)) void openInTextEditor(entry.path);
		else if (isSpreadsheet(entry)) void openSpreadsheet(entry.path);
		else if (isDocument(entry)) void openDocument(entry.path, isPdf(entry));
		else if (isPicturePath(entry.path)) void openImage(entry.path);
		else if (isMediaPath(entry.path)) void openVideo(entry.path);
		// Only a file nothing else opens is asked about: whether it reads as text.
		else if (unsniffed(entry)) void sniffText([entry]).then(() => this.open(entry));
		else if (isImage(entry)) {
			this.space.selected = [entry.path];
			this.sidebar = true;
		} else report('info', rpt("JIG can't show {name} yet. Workflows can still load, copy and move it.", { name: entry.name }), {}, 3000);
	}

	// ── As a file dialog ─────────────────────────────────────────────────────

	/** Whether the action has something to pick: a name, or the folder shown. */
	can_pick = $derived(!!this.space.path && (!!this.file_name.trim() || this.dialog?.mode === 'folder' || !!this.dialog?.folders));

	/** The name typed, with the extension a save adds when it has none of the dialog's. */
	#picked_name(): string {
		const { dialog } = this;
		const name = this.file_name.trim();
		const exts = dialog?.extensions;
		if (!name || dialog?.mode !== 'save' || !exts?.length || exts.some((x) => name.toLowerCase().endsWith(x))) return name;
		return name + (dialog.extension ?? exts[0]);
	}

	// As in Blender, the name turns red when saving would replace a file.
	replaces = $derived.by(() => {
		if (this.dialog?.mode !== 'save') return false;
		const name = this.#picked_name();
		return this.entries.some((e) => e.kind !== 'folder' && e.name === name);
	});

	async confirm(): Promise<void> {
		const request = this.dialog;
		const { space } = this;
		const name = this.#picked_name();
		if (!request || !space.path || !this.can_pick) return;
		const folder_mode = request.mode === 'folder';
		if (!name || folder_mode) {
			this.#props().ondone?.();
			await request.onpick(name ? join(space.path, name) : space.path);
			return;
		}
		// A folder's name goes into it, as Blender's does.
		const into = this.entries.find((e) => e.kind === 'folder' && e.name === name);
		if (into) {
			this.go(into.path);
			if (request.mode === 'open') this.file_name = '';
			return;
		}
		this.#props().ondone?.();
		await request.onpick(join(space.path, name));
	}

	cancel(): void {
		this.dialog?.oncancel?.();
		this.#props().ondone?.();
	}
}

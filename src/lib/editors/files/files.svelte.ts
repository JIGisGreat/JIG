/* Files for the File Browser and the Text Editor (docs/editors/file-browser/README.md): the
   engine's file operations (`/api/files…`), the file clipboard, and where files are opened. The
   engine does the work; paths are the engine's, not the browser's. */

import { ApiError, failure, type KeptError } from '#lib/app/errors.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { clientHeaders, report } from '#lib/app/engine.svelte.ts';
import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { locale, t } from '#lib/i18n/i18n.svelte.ts';
import { SvelteMap } from 'svelte/reactivity';
import { timeOf } from '#lib/app/time-of-day.ts';

/** A file's or folder's metadata (`files.describe` in the engine). */
export interface FileEntry {
	path: string;
	name: string;
	folder: string;
	stem: string;
	extension: string;
	kind: 'file' | 'folder' | 'other';
	size: number | null;
	modified: string;
	created: string;
	accessed: string;
	hidden: boolean;
	link: boolean;
	readonly: boolean;
	mime: string;
	target?: string;
	/** Folders: how many entries are inside. */
	items?: number | null;
	/** In a listing: the path from the folder listed. */
	relative?: string;
}

export interface Place {
	id: string;
	name: string;
	path: string;
	icon: string;
}

export const FILE_DRAG_TYPE = 'application/x-jig-files';

export const q = (params: Record<string, string | boolean | number>) =>
	new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])).toString();

/** A page of a folder's entries, from `offset`, and how many it has in all. */
export interface Listing {
	folder: FileEntry;
	entries: FileEntry[];
	offset: number;
	total: number;
}

/** A page of a folder's entries in the engine's order, at most `limit` (0: all); `folder-pages.ts`
    reads a whole one. */
export async function listFolder(path: string, hidden: boolean, offset = 0, limit = 0): Promise<Listing> {
	return api(`/api/files?${q({ path, hidden, offset, limit })}`);
}

export async function fileInfo(path: string, count = false): Promise<FileEntry & { exists: boolean; inside?: number }> {
	return api(`/api/files/info?${q({ path, count })}`);
}

export async function places(): Promise<{ places: Place[]; files: string }> {
	return api('/api/files/places');
}

/** A text file and its encoding: `auto` detects it
 * (docs/editors/text-editor/files.md#encodings). */
export async function readText(path: string, encoding = 'auto'): Promise<{ text: string; encoding: string; info: FileEntry }> {
	return api(`/api/files/text?${q({ path, encoding })}`);
}

export async function writeText(path: string, text: string, overwrite = true, encoding = 'utf-8'): Promise<{ path: string; info: FileEntry }> {
	return api('/api/files/text', { method: 'PUT', body: JSON.stringify({ path, text, overwrite, encoding }) });
}

export interface TextEncoding {
	id: string;
	label: string;
}

/** The encodings texts are read and saved in, the engine's (`files.ENCODINGS`), asked for once. */
export const encodings = $state<{ list: TextEncoding[] }>({ list: [] });
let asked: Promise<void> | null = null;
export function loadEncodings(): Promise<void> {
	asked ??= api<{ encodings: TextEncoding[] }>('/api/files/encodings').then(
		(r) => {
			encodings.list = r.encodings;
		},
		() => void (asked = null)
	);
	return asked;
}
export const encodingLabel = (id: string) => t.engine(encodings.list.find((e) => e.id === id)?.label) ?? id.toUpperCase();

export const rawUrl = (path: string) => `/api/files/raw?${q({ path })}`;

export async function copyFile(path: string, folder: string, name = '', overwrite = false): Promise<string> {
	return (await api<{ path: string }>('/api/files/copy', { method: 'POST', body: JSON.stringify({ path, folder, name, overwrite }) })).path;
}

export async function moveFile(path: string, folder: string, name = '', overwrite = false): Promise<string> {
	return (await api<{ path: string }>('/api/files/move', { method: 'POST', body: JSON.stringify({ path, folder, name, overwrite }) })).path;
}

export async function makeFolder(path: string): Promise<string> {
	return (await api<{ path: string }>('/api/files/folder', { method: 'POST', body: JSON.stringify({ path }) })).path;
}

/** What a deletion of several did: the paths gone, and those left, with why. */
export type Deleted = { deleted: string[] } & Record<'for_good' | 'failed', (KeptError & { path: string })[]>;

/** Into JIG's trash, or with `permanently` for good (docs/editors/file-browser/trash.md). */
export async function deleteFiles(paths: string[], contents: boolean, permanently = false): Promise<Deleted> {
	return api('/api/files/delete', { method: 'POST', body: JSON.stringify({ paths, contents, permanently }) });
}

// Archives and encryption (docs/editors/file-browser/nodes.md#archives-and-encryption). Each writes
// beside the file, refusing a name that's taken unless `overwrite`; the passphrase goes in the
// body, never the URL.

/** Compress's formats and the names Extract is offered for, the engine's (`archives.FORMATS`,
    `EXTENSIONS`), asked for once. */
export const archiveFormats = $state<{ formats: { id: string; label: string }[]; extensions: string[] }>({ formats: [], extensions: [] });
let asked_archives: Promise<void> | null = null;
export function loadArchiveFormats(): Promise<void> {
	asked_archives ??= api<typeof archiveFormats>('/api/files/archives').then(
		(r) => void Object.assign(archiveFormats, r),
		() => void (asked_archives = null)
	);
	return asked_archives;
}
export const isArchive = (name: string) => {
	const lower = name.toLowerCase();
	return archiveFormats.extensions.some((ext) => lower.endsWith(ext));
};
export const isEncrypted = (name: string) => /.\.age$/i.test(name);

/** A refusal because a name is taken, so the user can be asked whether to replace it: the path. */
export const takenPath = (e: unknown) => (e instanceof ApiError && e.code === 'taken' ? (e.info.path as string) : null);

const post = async (what: string, body: Record<string, unknown>) =>
	api<{ path: string }>(`/api/files/${what}`, { method: 'POST', body: JSON.stringify(body) });

/** Compress one, or several into one archive ("Archive" and the format's extension, beside the first). */
export async function compress(paths: string[], format: string, overwrite = false): Promise<string> {
	const [path, ...more] = paths;
	return (await post('compress', { path, more, format, overwrite })).path;
}

export async function extract(path: string, overwrite = false): Promise<string> {
	return (await post('extract', { path, overwrite })).path;
}

export async function encrypt(path: string, passphrase: string, overwrite = false): Promise<string> {
	return (await post('encrypt', { path, passphrase, overwrite })).path;
}

export async function decrypt(path: string, passphrase: string, overwrite = false): Promise<string> {
	return (await post('decrypt', { path, passphrase, overwrite })).path;
}

/** Upload a file from the user's computer into a folder, numbering its name if it's taken and
    `number` is asked for, and give the path it was written to. */
export async function upload(folder: string, file: File, overwrite = false, number = false): Promise<string> {
	const res = await fetch(`/api/files/raw?${q({ path: join(folder, file.name), overwrite, number })}`, {
		method: 'PUT',
		headers: { 'content-type': 'application/octet-stream', ...clientHeaders },
		body: file
	});
	const body = await res.json().catch(() => null);
	if (!res.ok) throw await failure(res, body);
	return body.path;
}

// ── Paths ────────────────────────────────────────────────────────────────────

/** The engine's separator, guessed from the path. */
export const sep = (path: string) => (/^[A-Za-z]:\\/.test(path) || (path.includes('\\') && !path.includes('/')) ? '\\' : '/');

export function join(folder: string, name: string): string {
	const s = sep(folder);
	return folder.endsWith(s) ? folder + name : `${folder}${s}${name}`;
}

/** The folder above, or null at a root. */
export function parent(path: string): string | null {
	const s = sep(path);
	const trimmed = path.length > 1 && path.endsWith(s) && !/^[A-Za-z]:\\$/.test(path) ? path.slice(0, -1) : path;
	const at = trimmed.lastIndexOf(s);
	if (at < 0 || trimmed === s || /^[A-Za-z]:\\?$/.test(trimmed)) return null;
	if (at === 0) return s;
	const up = trimmed.slice(0, at);
	return /^[A-Za-z]:$/.test(up) ? `${up}\\` : up;
}

export const baseName = (path: string) => path.slice(path.lastIndexOf(sep(path)) + 1) || path;

/** Whether `path` is `p` or inside it, as announcements name folders. */
export const within = (path: string, p: string) => path === p || path.startsWith(p.endsWith('/') ? p : `${p}/`) || path.startsWith(`${p}\\`);

/** Whether a path is whole (from a root or home) rather than taken from the files folder. */
export const isWhole = (path: string) => /^([\\/~]|[A-Za-z]:)/.test(path);

let files_folder: Promise<string> | null = null;
let known_folder = '';

/** The files folder's whole path once it's been asked for, or empty before. */
export const knownFilesFolder = () => known_folder;

/** The files folder's whole path, or empty when the engine can't say. */
export async function filesFolder(): Promise<string> {
	files_folder ??= places().then((p) => (known_folder = p.files));
	return files_folder.catch(() => {
		files_folder = null;
		return '';
	});
}

/** A picked path as a field keeps it: from the files folder when it's inside it, as Blender keeps
    paths relative to the .blend, so a workflow moved with its files still finds them. */
export async function shortPath(path: string): Promise<string> {
	const files = await filesFolder();
	if (!files) return path;
	if (path === files) return '';
	const s = sep(files);
	return path.startsWith(files.endsWith(s) ? files : files + s) ? path.slice(files.length + (files.endsWith(s) ? 0 : 1)) : path;
}

/** A path kept from the files folder made whole, as editors and announcements name files. */
export async function wholePath(path: string): Promise<string> {
	const files = isWhole(path) ? '' : await filesFolder();
	return files ? join(files, path) : path;
}

/** A path's folders from the root, for the breadcrumb; inside `home` (the files folder), from it,
    named `home_label` ("Home", as Places names it) rather than its whole path. */
export function crumbs(path: string, home = '', home_label = ''): { label: string; path: string }[] {
	const out: { label: string; path: string }[] = [];
	let at: string | null = path;
	while (at) {
		if (home && at === home) {
			out.unshift({ label: home_label || baseName(at) || at, path: at });
			break;
		}
		out.unshift({ label: baseName(at) || at, path: at });
		at = parent(at);
	}
	return out;
}

// ── Formatting ───────────────────────────────────────────────────────────────

export function fmtDate(iso: string | undefined): string {
	if (!iso) return '';
	const d = new Date(iso);
	const today = new Date();
	const same = d.toDateString() === today.toDateString();
	return same
		? timeOf(d, locale())
		: d.toLocaleDateString(locale(), { year: 'numeric', month: 'short', day: 'numeric' });
}

const TEXT_TYPES = new Set([
	'txt', 'md', 'markdown', 'json', 'jsonl', 'yaml', 'yml', 'toml', 'ini', 'cfg', 'conf', 'csv', 'tsv', 'log', 'xml', 'html',
	'htm', 'css', 'js', 'mjs', 'ts', 'py', 'sh', 'bash', 'zsh', 'svelte', 'sql', 'env', 'rst', 'tex', 'srt', 'vtt',
	'fountain'
]);

/** Files whose extension no table knows (`.surql`, `.zig`) are listed with no type: the engine
    reads the start of one only when asked about that file (`fileInfo`), not for every entry of a
    listing. What `sniffText` found is kept here, by path and modified time, so `isText` follows it. */
const sniffed = new SvelteMap<string, boolean>();
type Sniffable = Pick<FileEntry, 'extension' | 'mime' | 'kind'> & { path?: string; modified?: string };
const sniffKey = (e: Sniffable) => `${e.path}|${e.modified}`;
const unknownType = (e: Sniffable) => e.kind === 'file' && !!e.path && !!e.extension && !e.mime && !TEXT_TYPES.has(e.extension.toLowerCase());

/** Whether a file's extension is unknown and the engine hasn't been asked yet. */
export const unsniffed = (e: Sniffable) => unknownType(e) && !sniffed.has(sniffKey(e));

/** Ask the engine whether files of an unknown extension read as text, a few at a time, so
    `isText` knows (the Text Editor's Open filter, opening a file, the sidebar's preview). */
export async function sniffText(entries: Sniffable[]): Promise<void> {
	const todo = entries.filter((e) => unknownType(e) && !sniffed.has(sniffKey(e)));
	const run = async () => {
		for (let e = todo.pop(); e; e = todo.pop()) {
			const key = sniffKey(e);
			sniffed.set(key, (await fileInfo(e.path!).catch(() => null))?.mime?.startsWith('text/') ?? false);
		}
	};
	await Promise.all(Array.from({ length: Math.min(6, todo.length) }, run));
}

/** Whether a file is probably text, for opening it in the Text Editor. The engine has the last
    word: it refuses files that aren't. */
export function isText(e: Pick<FileEntry, 'extension' | 'mime' | 'kind' | 'name'> & { path?: string; modified?: string }): boolean {
	if (e.kind !== 'file') return false;
	if (TEXT_TYPES.has(e.extension.toLowerCase()) || e.mime.startsWith('text/')) return true;
	if (unknownType(e)) return sniffed.get(sniffKey(e)) ?? false;
	return !e.extension && !e.mime; // README, Makefile, .bashrc
}

export const isImage = (e: Pick<FileEntry, 'mime'>) => e.mime.startsWith('image/');

/** Pictures a browser doesn't draw (an EXR's half floats, a TIFF, a Radiance HDR, a Photoshop or
    Targa file), so the sidebar and thumbnails don't try. The Image Viewer opens some of them (EXR,
    TIFF: `isPicturePath`), not all. HEIC and JXL only some browsers draw, so they're tried. */
const UNDRAWN = new Set(['exr', 'hdr', 'tif', 'tiff', 'psd', 'tga']);
export const browserDraws = (e: Pick<FileEntry, 'extension'>) => !UNDRAWN.has(e.extension.toLowerCase());

export function fileIcon(e: Pick<FileEntry, 'kind' | 'extension' | 'mime' | 'link' | 'name'>): string {
	if (e.kind === 'folder') return e.link ? 'lucide:folder-symlink' : 'lucide:folder';
	if (e.kind === 'other') return 'lucide:file-question';
	const ext = e.extension.toLowerCase();
	if (ext === 'json' && e.name.endsWith('.jig.json')) return 'lucide:workflow';
	if (ext === 'md' || ext === 'markdown') return 'lucide:file-text';
	if (ext === 'fountain') return 'lucide:clapperboard';
	if (ext === 'json' || ext === 'yaml' || ext === 'yml' || ext === 'toml') return 'lucide:file-json';
	if (['py', 'js', 'ts', 'mjs', 'sh', 'bash', 'svelte', 'html', 'css', 'sql'].includes(ext)) return 'lucide:file-code';
	if (e.mime.startsWith('image/')) return 'lucide:file-image';
	if (e.mime.startsWith('audio/')) return 'lucide:file-audio';
	if (e.mime.startsWith('video/')) return 'lucide:file-video';
	if (ext === 'jig') return 'lucide:package';
	if (['gltf', 'glb', 'obj', 'usd', 'usda', 'usdc', 'usdz'].includes(ext)) return 'lucide:box';
	if (['zip', 'gz', 'tar', 'xz', '7z', 'rar', 'bz2'].includes(ext)) return 'lucide:file-archive';
	if (['csv', 'tsv', 'xlsx', 'xlsm', 'xlsb', 'xls', 'ods'].includes(ext)) return 'lucide:file-spreadsheet';
	return isText(e) ? 'lucide:file-text' : 'lucide:file';
}

/** A file's type for the list's Type column, which sorts as Sort By's Type does: its extension. */
export function fileType(e: Pick<FileEntry, 'kind' | 'extension'>): string {
	if (e.kind === 'folder') return t('Folder');
	if (e.kind === 'other') return t('Other');
	return e.extension ? e.extension.toUpperCase() : t('File');
}

// ── The file clipboard (Ctrl+C / Ctrl+X, Ctrl+V) ─────────────────────────────

export const clipboard = $state<{ paths: string[]; cut: boolean }>({ paths: [], cut: false });

// ── Places: bookmarks and recent folders, saved with the layout ──────────────

const RECENT = 10;

export function rememberFolder(path: string): void {
	const recent = [path, ...layout.places.recent.filter((p) => p !== path)].slice(0, RECENT);
	if (recent.join('\n') !== layout.places.recent.join('\n')) layout.places.recent = recent;
}

export function toggleBookmark(path: string): void {
	const b = layout.places.bookmarks;
	layout.places.bookmarks = b.includes(path) ? b.filter((p) => p !== path) : [...b, path];
}

// ── Opening files elsewhere ──────────────────────────────────────────────────

/** Ask the Text Editor to open a path, through its area state, and the Terminal to start a shell
    in a folder. Set by their modules, so this module doesn't import them. */
export const opener: {
	text: ((area: AreaLeaf, path: string) => Promise<void>) | null;
	terminal: ((folder: string) => Promise<void>) | null;
} = { text: null, terminal: null };

/** Open a text file in a Text Editor of this workspace: the one used last, else the first, else
    one opened as Preferences › Interface says
    (docs/editors/window/editor-types.md#opening-editors). One kept on another text (Keep This Text
    Here) is passed over. */
export async function openInTextEditor(path: string): Promise<void> {
	const free = (a: AreaLeaf) => {
		const s = a.spaces.text as { pinned?: boolean; text?: string | null; path?: string | null } | undefined;
		return !s?.pinned || !s.text || s.path === path;
	};
	const target = await editorArea('text', layout.lastText, free);
	if (target && opener.text) await opener.text(target, path);
}

/** Whether Show in File Browser is offered: not on a wall display, which has no window to show
    one in (docs/editors/dashboard/wall-display.md). */
export const canShowInFileBrowser = (): boolean => !onWall();

/** Show a path in a File Browser of this workspace: a folder listed, a file selected in its
    folder (the Resource Manager's collections, docs/library/projects.md#collections). */
export async function showInFileBrowser(path: string, folder: boolean): Promise<void> {
	const target = await editorArea('files');
	if (!target) return;
	target.spaces.files ??= {};
	const s = target.spaces.files as { path?: string | null; selected?: string[] };
	s.path = folder ? path : (parent(path) ?? path);
	s.selected = folder ? [] : [path];
}

/** Says what failed, its sentence given the error's text: `failed(e, (error) => rpt("Couldn't open {name}: {error}", { name, error }))`. */
export function failed(e: unknown, say: (error: string) => string): void {
	report('error', say(e instanceof Error ? e.message : String(e)));
}

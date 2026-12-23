/* Open texts (docs/editors/text-editor/README.md): files open in Text Editors, and new texts not
   saved yet. Like open workflows, several can be open, areas showing the same text share it, and
   unsaved changes are kept until it's saved or closed.

   A text's file can change elsewhere (a workflow's Save Text, another tab, another program). As
   with a workflow changed elsewhere
   (docs/architecture/operations/how-it-works.md#keeping-views-current), a text with no unsaved
   changes is reloaded with a message; one with unsaved changes is marked, and saving replaces the
   other version. A text whose file is gone closes, unless it has unsaved changes. */

import { mine, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { findArea, layout, shownAreas, space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { baseName, failed, fileInfo, opener, readText, within, writeText, type FileEntry } from '../files/files.svelte.ts';
import { unowned } from '#lib/utils/unowned.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { opensContent } from '#lib/app/editor-sockets.ts';

export interface TextSpace extends Record<string, unknown> {
	/** The open text shown (its key), and its path, to open it again after a reload. */
	text: string | null;
	path: string | null;
	sidebar: boolean;
	/** The toolbar (T), the text's outline (docs/editors/text-editor/editing.md#outline). */
	outline?: boolean;
	/** Keep This Text Here: opening a file elsewhere (a File Browser, a skill's SKILL.md) leaves
	    this area on its text, as other editors' pins do (docs/editors/text-editor/editing.md#layout).
	    */
	pinned?: boolean;
	/** The editing mode Ctrl+E goes back to from Reading
	 * (docs/editors/text-editor/editing.md#markdowns-modes). */
	editing?: 'source' | 'live';
	/** The text a dashboard's wire gave it (its key), which the next value it gives replaces
	    while it's still as given (docs/editors/dashboard/placements.md#area-widgets). */
	wired?: string | null;
}

export function textSpace(area: AreaLeaf): TextSpace {
	return areaSpace<TextSpace>(area, 'text', () => ({ text: null, path: null, sidebar: false }));
}

let next = 1;

export class Text {
	/** Stable while open: the path can change (Save As). */
	readonly key = `t${next++}`;
	path = $state<string | null>(null);
	name = $state(newName('Text'));
	content = $state('');
	/** What's on disk, as last read or saved. Null for a text never saved. */
	saved = $state<string | null>(null);
	/** What the file is read and saved in (docs/editors/text-editor/files.md#encodings). */
	encoding = $state('utf-8');
	/** The encoding asked for (Reopen or Save with Encoding), which reloading keeps rather than
	    detecting it again. */
	asked = $state<string | null>(null);
	info = $state<FileEntry | null>(null);
	/** The file changed elsewhere while this had unsaved changes. */
	changedElsewhere = $state<string | null>(null);
	/** The file was deleted (or moved away) while this had unsaved changes: by whom. */
	deleted = $state<string | null>(null);
	dirty = $derived(this.content !== (this.saved ?? ''));

	constructor(path: string | null, name?: string) {
		this.path = path;
		this.name = name ?? (path ? baseName(path) : newName('Text'));
	}

	async reload(): Promise<void> {
		if (!this.path) return;
		const { text, encoding, info } = await readText(this.path, this.asked ?? 'auto');
		// The engine's full path, as it names files when announcing changes to them.
		this.path = info.path;
		this.content = text;
		this.saved = text;
		this.encoding = encoding;
		this.info = info;
		this.changedElsewhere = null;
		this.deleted = null;
	}

	/** Save to its path, or to `path` (Save As). */
	async save(path?: string): Promise<boolean> {
		const target = path ?? this.path;
		if (!target) return false;
		const content = this.content;
		try {
			const res = await writeText(target, content, true, this.encoding);
			this.path = res.path;
			this.name = baseName(res.path);
			this.saved = content;
			this.info = res.info;
			this.changedElsewhere = null;
			this.deleted = null;
			return true;
		} catch (e) {
			failed(e, (error) => rpt("Couldn't save “{name}”: {error}", { name: this.name, error }));
			return false;
		}
	}

	/** Read the file again in `encoding` (`auto` detects it), dropping unsaved changes. */
	async reopenWith(encoding: string): Promise<void> {
		const was = this.asked;
		this.asked = encoding === 'auto' ? null : encoding;
		try {
			await this.reload();
		} catch (e) {
			this.asked = was;
			failed(e, (error) => rpt("Couldn't reopen “{name}”: {error}", { name: this.name, error }));
		}
	}

	/** Save in `encoding` from now on. A text never saved takes it for its first save. */
	async saveWith(encoding: string): Promise<boolean> {
		const was = [this.encoding, this.asked] as const;
		this.encoding = encoding;
		this.asked = encoding;
		if (!this.path || (await this.save())) return true;
		[this.encoding, this.asked] = was;
		return false;
	}
}

export const texts = $state<{ open: Text[] }>({ open: [] });

export function findText(key: string | null | undefined): Text | undefined {
	return key ? texts.open.find((t) => t.key === key) : undefined;
}

/** The text a new Text Editor area shows, as a new Terminal area shows the session there is:
    the one in the Text Editor used last, else the one opened last. */
function textShownLast(): Text | undefined {
	const last = findArea(layout.lastText);
	return (last && findText(textSpace(last).text)) || texts.open.at(-1);
}

/** What an area shows as it's set up. After a reload the open texts are gone, so the file it
    showed is opened again; a new area showing nothing shows the open text (`textShownLast`),
    and one Close left empty stays so until it's set up again. */
export function startShowing(s: TextSpace): void {
	if (findText(s.text)) return;
	const shown = (txt: Text) => Object.assign(s, { text: txt.key, path: txt.path });
	if (s.path) {
		const path = s.path;
		void openText(path).then((txt) => (txt ? shown(txt) : (s.path = null)));
	} else if (!s.text) {
		const last = textShownLast();
		if (last) shown(last);
	}
}

/** Open a file, or the text already open for it. */
export async function openText(path: string): Promise<Text | null> {
	const open = texts.open.find((t) => t.path === path);
	if (open) return open;
	const text = unowned(() => new Text(path));
	try {
		await text.reload();
	} catch (e) {
		failed(e, (error) => rpt("Couldn't open {name}: {error}", { name: baseName(path), error }));
		return null;
	}
	const same = texts.open.find((t) => t.path === text.path);
	if (same) return same;
	texts.open = [...texts.open, text];
	return text;
}

/** A new text, named like Blender's: Text, Text.001, … */
export function newText(): Text {
	const taken = new Set(texts.open.map((t) => t.name));
	const base = newName('Text');
	let name = base;
	for (let i = 1; taken.has(name); i++) name = `${base}.${String(i).padStart(3, '0')}`;
	const text = unowned(() => new Text(null, name));
	texts.open = [...texts.open, text];
	return text;
}

// ── What a dashboard's wire gives it (docs/editors/dashboard/placements.md#area-widgets) ──

/** A file shown as Open shows it: the text open for it, or it opened. */
function fileIn(s: TextSpace, path: string): void {
	if (s.path === path && findText(s.text)) return;
	s.path = path;
	s.text = texts.open.find((t) => t.path === path)?.key ?? null;
	if (s.text) return;
	void openText(path).then((txt) => {
		if (txt && s.path === path) s.text = txt.key;
	});
}

/** Text shown as a text of its own, as New makes one: the one given before while it's unsaved
    and unchanged, else a new one. It's a result shown, so it isn't unsaved work. */
function valueIn(s: TextSpace, value: string): void {
	const was = findText(s.wired);
	const txt = was && !was.path && !was.dirty && s.text === was.key ? was : newText();
	txt.content = value;
	txt.saved = value;
	s.text = txt.key;
	s.path = null;
	s.wired = txt.key;
}

opensContent('text', 'file', (s, v) => fileIn(s as TextSpace, String(v)));
opensContent('text', 'text', (s, v) => valueIn(s as TextSpace, String(v)));

/** A new text, shown in a Text Editor not kept to another (File › Add › Text). */
export async function showNewText(): Promise<void> {
	const area = await editorArea('text', layout.lastText, (a) => !textSpace(a).pinned || !textSpace(a).text);
	if (!area) return;
	const text = newText();
	Object.assign(textSpace(area), { text: text.key, path: null });
}

/** Close a text. Every area showing it moves to a neighbour, as Blender's Unlink does. */
export function closeText(text: Text): void {
	const at = texts.open.indexOf(text);
	if (at < 0) return;
	texts.open = texts.open.filter((t) => t !== text);
	const next = texts.open[Math.min(at, texts.open.length - 1)] ?? null;
	for (const ws of layout.workspaces) {
		for (const a of shownAreas(ws)) {
			const s = a.type === 'text' || a.spaces.text ? textSpace(a) : null;
			if (s && s.text === text.key) {
				s.text = next?.key ?? null;
				s.path = next?.path ?? null;
			}
		}
	}
}

/** Show a path in a Text Editor area (the File Browser's double-click). */
async function showIn(area: AreaLeaf, path: string): Promise<void> {
	const text = await openText(path);
	if (!text) return;
	const s = textSpace(area);
	s.text = text.key;
	s.path = text.path;
}
opener.text = showIn;

export const anyUnsavedText = () => texts.open.some((t) => t.dirty);

// ── Files changed elsewhere ──────────────────────────────────────────────────

/** A text's file is gone (deleted, or moved away). With no unsaved changes nothing is lost, so it
    closes (3a8d); with them it stays open, unsaved, and saving writes the file again. */
function gone(text: Text, who: string): void {
	if (!texts.open.includes(text)) return;
	if (!text.dirty) {
		closeText(text);
		report('info', rpt('Closed “{name}”: its file was deleted or moved by {who}.', { name: text.name, who }), {}, 4000);
		return;
	}
	if (text.deleted) return;
	text.saved = null;
	text.deleted = who;
	report('warning', rpt('“{name}” was deleted or moved by {who}. Save it to keep it.', { name: text.name, who }));
}

/** Changed (or gone) on disk: reload a text with no unsaved changes, mark one with them. */
async function changed(text: Text, who: string): Promise<void> {
	if (text.dirty) {
		if (text.path && (await exists(text.path)) === false) return gone(text, who);
		text.changedElsewhere = who;
		report('warning', rpt('“{name}” was changed by {who}. Saving replaces that version.', { name: text.name, who }));
		return;
	}
	try {
		await text.reload();
		report('info', rpt('Reloaded “{name}”: changed by {who}.', { name: text.name, who }), {}, 3000);
	} catch (e) {
		if (text.path && (await exists(text.path)) === false) return gone(text, who);
		unreadable(text, who, e);
	}
}

/** The file is still there but can't be read as text (another program made it a picture, say): what
    this shows is no longer the file, so it's marked as changed elsewhere, with the banner, and
    saving would replace the other program's file knowingly (QA-44). */
function unreadable(text: Text, who: string, e: unknown): void {
	if (text.changedElsewhere) return;
	text.changedElsewhere = who;
	report('warning', rpt('“{name}” was changed by {who} and can\'t be read as text now: {error}. Saving replaces that version.', { name: text.name, who, error: e instanceof Error ? e.message : String(e) }));
}

async function exists(path: string): Promise<boolean | null> {
	try {
		return (await fileInfo(path)).exists;
	} catch {
		return null; // the engine is away: don't know
	}
}

/** Look at a text's file on disk, for changes JIG wasn't told about (another program, the
    Terminal). Run when the pointer enters a Text Editor, as Blender checks its texts. */
export async function checkDisk(text: Text): Promise<void> {
	const path = text.path;
	if (!path || text.deleted) return;
	let info: FileEntry & { exists: boolean };
	try {
		info = await fileInfo(path);
	} catch {
		return;
	}
	if (text.path !== path) return;
	if (!info.exists) gone(text, t('another program'));
	else if (text.info && info.modified !== text.info.modified && !text.changedElsewhere) {
		text.info = info; // asked once per change
		await changed(text, t('another program'));
	}
}

// Announced changes: a file's own path means it changed; a folder it's in (one deleted or moved,
// or where a command ran) means it may be gone.
onDataChange((c) => {
	if (c.what !== 'files' && c.what !== '*') return;
	const own = c.what === 'files' && mine(c);
	const who = own ? t('you') : (c.by?.text ?? t('something else'));
	for (const text of [...texts.open]) {
		const path = text.path;
		if (!path) continue;
		if (c.what === '*') {
			if (!text.dirty) void text.reload().catch(async (e) => ((await exists(path)) === false ? gone(text, who) : unreadable(text, who, e)));
			continue;
		}
		if (!c.paths?.some((p) => within(path, p))) continue;
		// Our own changes (saving this text) only matter if they took the file away.
		if (!own && c.paths.includes(path)) void changed(text, who);
		else void exists(path).then((found) => found === false && gone(text, who));
	}
});

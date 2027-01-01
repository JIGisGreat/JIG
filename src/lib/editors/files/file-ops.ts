/* What the File Browser does to files (docs/editors/file-browser/README.md): renaming, new folders,
   copy, cut and paste, deleting, archives and encryption, and dragging and dropping, for one
   Browser. */

import { report } from '#lib/app/engine.svelte.ts';
import { newName, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { ApiError, errorText } from '#lib/app/errors.ts';
import { NODE_DRAG_TYPE } from '#lib/graph/editor.svelte.ts';
import { copyText } from '#lib/utils/clipboard.ts';
import { dragLabel } from '#lib/utils/drag_image.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import type { Ask, Browser } from './browser.svelte.ts';
import {
	baseName, clipboard, compress, copyFile, decrypt, deleteFiles, encrypt, extract, failed, FILE_DRAG_TYPE, fileInfo, join,
	makeFolder, moveFile, parent, sep, takenPath, upload, type FileEntry
} from './files.svelte.ts';
import { underWay } from './trash.svelte.ts';

export const countLabel = (n: number) => t(['{n} item', '{n} items'], { n });

/** On a wall display the File Browser only browses
    (docs/editors/dashboard/wall-display.md#editors-on-a-wall): what would change a file says so
    instead, by a key, a menu or a drop. */
function walled(): boolean {
	if (onWall()) report('info', rpt("Files can't be changed on a wall display."), {}, 2500);
	return onWall();
}

// ── Renaming and new folders ─────────────────────────────────────────────

export function startRename(b: Browser, entry: FileEntry | null = b.active): void {
	if (!entry || walled()) return;
	b.renaming = entry.path;
	b.new_name = entry.name;
}

export async function finishRename(b: Browser): Promise<void> {
	const path = b.renaming;
	b.renaming = null;
	const name = b.new_name.trim();
	if (!path || !name || name === baseName(path)) return;
	try {
		const to = await moveFile(path, '', name);
		b.space.selected = [to];
	} catch (e) {
		failed(e, (error) => rpt("Couldn't rename {name}: {error}", { name: baseName(path), error }));
	}
}

export function renameKey(b: Browser, e: KeyboardEvent): void {
	e.stopPropagation();
	if (e.key === 'Enter') {
		e.preventDefault();
		void finishRename(b);
	} else if (e.key === 'Escape') {
		b.renaming = null;
	}
}

/** A name that's free in the folder shown: "notes copy.md", "notes copy 2.md". */
function free_name(name: string, taken: Set<string>): string {
	if (!taken.has(name)) return name;
	const dot = name.lastIndexOf('.');
	const [stem, ext] = dot > 0 ? [name.slice(0, dot), name.slice(dot)] : [name, ''];
	for (let i = 1; ; i++) {
		const next = (i > 1 ? newName('{name} copy {n}', { name: stem, n: String(i) }) : newName('{name} copy', { name: stem })) + ext;
		if (!taken.has(next)) return next;
	}
}

export async function newFolder(b: Browser): Promise<void> {
	if (!b.space.path || walled()) return;
	const name = free_name(newName('New Folder'), new Set(b.entries.map((e) => e.name)));
	try {
		const made = await makeFolder(join(b.space.path, name));
		await b.load();
		b.space.selected = [made];
		b.renaming = made;
		b.new_name = name;
	} catch (e) {
		failed(e, (error) => rpt("Couldn't make the folder: {error}", { error }));
	}
}

// ── Copying, moving and deleting ─────────────────────────────────────────

/** Copy or move paths into a folder. Copies into the folder they're in get free names. */
async function transfer(b: Browser, paths: string[], into: string, cut: boolean) {
	const taken = new Set(into === b.space.path ? b.entries.map((e) => e.name) : []);
	const done: string[] = [];
	for (const p of paths) {
		if (cut && parent(p) === into) continue;
		if (cut && (into === p || into.startsWith(p + '/') || into.startsWith(p + '\\'))) {
			report('warning', rpt("{name} can't go inside itself.", { name: baseName(p) }));
			continue;
		}
		try {
			const name = !cut && parent(p) === into ? free_name(baseName(p), taken) : '';
			if (name) taken.add(name);
			done.push(cut ? await moveFile(p, into, name) : await copyFile(p, into, name));
		} catch (e) {
			failed(e, (error) => (cut ? rpt("Couldn't move {name}: {error}", { name: baseName(p), error }) : rpt("Couldn't copy {name}: {error}", { name: baseName(p), error })));
		}
	}
	if (into === b.space.path && done.length) b.space.selected = done;
}

export function copy(b: Browser, cut: boolean): void {
	if (!b.space.selected.length || (cut && walled())) return;
	clipboard.paths = [...b.space.selected];
	clipboard.cut = cut;
	const n = clipboard.paths.length;
	report('info', cut ? rpt(['Cut {n} item. Paste with Ctrl+V.', 'Cut {n} items. Paste with Ctrl+V.'], { n }) : rpt(['Copied {n} item. Paste with Ctrl+V.', 'Copied {n} items. Paste with Ctrl+V.'], { n }), {}, 2000);
}

export async function paste(b: Browser): Promise<void> {
	if (!b.space.path || !clipboard.paths.length || walled()) return;
	const { paths, cut } = clipboard;
	if (cut) clipboard.paths = [];
	await transfer(b, paths, b.space.path, cut);
}

/** Asks before deleting what's selected: into the trash, or `permanently` (Shift+Delete). */
export async function askDelete(b: Browser, permanently = false): Promise<void> {
	const paths = [...b.space.selected];
	if (!paths.length || walled()) return;
	let inside = 0;
	for (const e of b.selected_entries.filter((x) => x.kind === 'folder')) {
		inside += (await fileInfo(e.path, true).catch(() => null))?.inside ?? 0;
	}
	b.confirm_delete = { paths, inside, permanently };
}

/** Deletes what was asked about, in one request. What can only be deleted for good (in the
    trash already, or too big to copy into it from another disk) is asked about again, with the
    engine's reason (docs/editors/file-browser/trash.md#into-the-trash). */
export async function reallyDelete(b: Browser): Promise<void> {
	const paths = onWall() ? [] : (b.confirm_delete?.paths ?? []);
	const permanently = !!b.confirm_delete?.permanently;
	b.confirm_delete = null;
	if (!paths.length) return;
	const n = paths.length;
	const done = underWay(b, permanently ? rpt(['Deleting {n} item…', 'Deleting {n} items…'], { n }) : rpt(['Moving {n} item to the trash…', 'Moving {n} items to the trash…'], { n }));
	try {
		const r = await deleteFiles(paths, true, permanently);
		b.space.selected = [];
		const gone = r.deleted.length;
		if (gone && !permanently) report('info', rpt(['Moved {n} item to the trash.', 'Moved {n} items to the trash.'], { n: gone }), {}, 2500);
		const [first] = r.failed;
		if (first) {
			const values = { name: baseName(first.path), error: errorText(first, rpt.engine), n: r.failed.length };
			report('error', r.failed.length === 1 ? rpt("Couldn't delete {name}: {error}", values) : rpt("Couldn't delete {n} items. {name}: {error}", values));
		}
		if (r.for_good.length) {
			b.confirm_delete = {
				paths: r.for_good.map((x) => x.path), inside: 0, permanently: true,
				why: r.for_good.length === 1 ? errorText(r.for_good[0], rpt.engine) : undefined
			};
		}
	} catch (e) {
		failed(e, (error) => rpt("Couldn't delete {name}: {error}", { name: baseName(paths[0]), error }));
	} finally {
		done();
	}
}

export async function copyPath(b: Browser, entry: FileEntry | null = b.active): Promise<void> {
	const text = entry?.path ?? b.space.path;
	if (!text) return;
	try {
		await copyText(text);
		report('info', rpt('Copied the path.'), {}, 1500);
	} catch {
		report('warning', rpt("The browser didn't allow copying."));
	}
}

// ── Archives and encryption (docs/editors/file-browser/nodes.md#archives-and-encryption) ──

/** Replacing the one thing an operation writes, `replaced` saying with what. */
const replacing = (replaced: () => string) => (taken: string): Ask => ({
	title: t('Replace “{name}”?', { name: baseName(taken) }),
	description: replaced()
});

/** Run one of them, selecting what it made; `say` is its error's sentence, `ask` asks about the
    path that's taken, and `handled` takes an error its caller shows itself. */
async function archive_op(
	b: Browser,
	say: (error: string) => string,
	ask: (taken: string) => Ask,
	run: (overwrite: boolean) => Promise<string>,
	handled = (_e: unknown) => false
) {
	if (walled()) return;
	const done = async (overwrite: boolean) => {
		const made = await run(overwrite);
		if (parent(made) === b.space.path) b.space.selected = [made];
	};
	try {
		await done(false);
	} catch (e) {
		if (handled(e)) return;
		const taken = takenPath(e);
		if (taken === null) return failed(e, say);
		b.confirm_replace = {
			...ask(taken),
			run: () => done(true).catch((e2) => failed(e2, say))
		};
	}
}

/** Compress what's selected: one into an archive of its name, several into one archive. */
export function compressTo(b: Browser, entries: FileEntry[], format: string): Promise<void> {
	const name = entries.length === 1 ? entries[0].name : t(['{n} item', '{n} items'], { n: entries.length });
	return archive_op(
		b,
		(error) => rpt("Couldn't compress {name}: {error}", { name, error }),
		replacing(() => tip("It's already there. It's replaced with the new archive. This can't be undone.")),
		(o) => compress(entries.map((e) => e.path), format, o)
	);
}

export async function extractAll(b: Browser, paths: string[]): Promise<void> {
	/** Where `path` is from the folder shown, or all of it from elsewhere. */
	const here = (path: string) => (b.space.path && path.startsWith(b.space.path + sep(path)) ? path.slice(b.space.path.length + 1) : path);
	// Extracting merges folders, so what's taken is the first file it would replace.
	const ask = (p: string) => (taken: string): Ask => ({
		title: t("Extract “{name}” over what's there?", { name: baseName(p) }),
		description: tip("{path} is already there, and maybe more. Files are replaced with the archive's, and folders merged with its. This can't be undone.", { path: here(taken) })
	});
	for (const p of paths) await archive_op(b, (error) => rpt("Couldn't extract {name}: {error}", { name: baseName(p), error }), ask(p), (o) => extract(p, o));
}

/** Encrypt or decrypt `path` with a passphrase; a wrong one's message comes back, to try again. */
export async function usePassphrase(b: Browser, mode: 'encrypt' | 'decrypt', path: string, given: string): Promise<string> {
	const folder = mode === 'decrypt' && baseName(path).toLowerCase().endsWith('.tar.age');
	let wrong = '';
	await archive_op(
		b,
		(error) => (mode === 'encrypt' ? rpt("Couldn't encrypt {name}: {error}", { name: baseName(path), error }) : rpt("Couldn't decrypt {name}: {error}", { name: baseName(path), error })),
		replacing(() =>
			mode === 'encrypt' ? tip("It's already there. It's replaced with the encrypted file. This can't be undone.")
			: folder ? tip("It's already there. It's replaced with the decrypted folder. This can't be undone.")
			: tip("It's already there. It's replaced with the decrypted file. This can't be undone.")
		),
		(o) => (mode === 'encrypt' ? encrypt : decrypt)(path, given, o),
		(e) => e instanceof ApiError && e.code === 'wrong_passphrase' && !!(wrong = e.message)
	);
	return wrong;
}

// ── Dragging and dropping ────────────────────────────────────────────────

export function dragstart(b: Browser, e: DragEvent, entry: FileEntry): void {
	const { space } = b;
	if (!space.selected.includes(entry.path)) space.selected = [entry.path];
	const paths = space.selected.length ? [...space.selected] : [entry.path];
	e.dataTransfer?.setData(FILE_DRAG_TYPE, JSON.stringify(paths));
	// Onto a node editor: a node that loads it
	// (docs/editors/file-browser/browsing.md#working-with-files).
	e.dataTransfer?.setData(NODE_DRAG_TYPE, `${entry.kind === 'folder' ? 'folder' : 'file'}:${entry.path}`);
	e.dataTransfer?.setData('text/plain', paths.join('\n'));
	if (e.dataTransfer) e.dataTransfer.effectAllowed = 'copyMove';
	dragLabel(e, paths.length > 1 ? countLabel(paths.length) : baseName(entry.path));
}

function accepts(e: DragEvent): boolean {
	if (onWall()) return false;
	const types = e.dataTransfer?.types ?? [];
	return types.includes(FILE_DRAG_TYPE) || types.includes('Files');
}

export function dragover(b: Browser, e: DragEvent, into: string | null): void {
	if (!accepts(e) || !into) return;
	e.preventDefault();
	e.stopPropagation();
	b.drop_target = into;
	if (e.dataTransfer) e.dataTransfer.dropEffect = e.ctrlKey || e.dataTransfer.types.includes('Files') ? 'copy' : 'move';
}

export async function drop(b: Browser, e: DragEvent, into: string | null): Promise<void> {
	if (!accepts(e) || !into) return;
	e.preventDefault();
	e.stopPropagation();
	b.drop_target = null;
	const dropped = [...(e.dataTransfer?.files ?? [])];
	if (dropped.length && !e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) {
		// What's taken is asked about once, after the rest are in.
		const send = async (files: File[], overwrite: boolean) => {
			const taken: File[] = [];
			let n = 0;
			for (const f of files) {
				try {
					await upload(into, f, overwrite);
					n++;
				} catch (err) {
					if (!overwrite && takenPath(err) !== null) taken.push(f);
					else failed(err, (error) => rpt("Couldn't upload {name}: {error}", { name: f.name, error }));
				}
			}
			if (n) report('info', rpt(['Uploaded {n} item to {folder}.', 'Uploaded {n} items to {folder}.'], { n, folder: baseName(into) || into }), {}, 2500);
			if (!taken.length) return;
			const one = taken.length === 1;
			b.confirm_replace = {
				title: one ? t('Replace “{name}”?', { name: taken[0].name }) : t(['Replace {n} item?', 'Replace {n} items?'], { n: taken.length }),
				description: tip(
					["{names} is already there, and replaced with the file dropped. This can't be undone.", "{names} are already there, and replaced with the files dropped. This can't be undone."],
					{ n: taken.length, names: listOf(taken.map((f) => f.name)) }
				),
				run: () => send(taken, true)
			};
		};
		await send(dropped, false);
		return;
	}
	const paths = JSON.parse(e.dataTransfer?.getData(FILE_DRAG_TYPE) || '[]') as string[];
	await transfer(b, paths.filter((p) => p !== into), into, !e.ctrlKey);
}


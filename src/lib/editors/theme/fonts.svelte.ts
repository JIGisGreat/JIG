/* Fonts (docs/library/fonts.md) as the editor sees them: the list, files added from disk or
   dropped from this computer, each to its family's font, and changes as undo steps. The window,
   Present and the print page draw with them through `@font-face` rules (`applyFonts`): every
   font's, which a browser downloads only for text drawn in it, so a font is loaded where a theme
   uses it. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { fontFaceCss } from './font-faces.ts';

export const FONT_EXTENSIONS = ['.ttf', '.otf', '.woff', '.woff2'];

export interface FontFile {
	file: string;
	/** A CSS weight, or a variable font's range ("100 900"). */
	weight: string;
	style: 'normal' | 'italic';
	style_name: string;
}

export interface FontInfo {
	key: string;
	id: string;
	type: 'font';
	/** Its family's, as a theme's font families name it. */
	name: string;
	description: string;
	catalogue: string | null;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
	preview: string;
	files: FontFile[];
	updated: string | null;
	/** The file just added, from an add. */
	added?: string;
}

export const fonts = $state<{ list: FontInfo[]; loaded: boolean }>({ list: [], loaded: false });

const call = <T>(method: string, path: string, body?: unknown) => engineCall<T>(method, path, body, { record: 'fonts' });

/** Where one of a font's files is served. */
export const fontFileUrl = (id: string, file: string): string => `/api/fonts/${id}/files/${encodeURIComponent(file)}`;

let listing: Promise<void> | null = null;

export function loadFonts(): Promise<void> {
	listing ??= (async () => {
		try {
			const res = await fetch('/api/fonts');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			fonts.list = ((await res.json()) as { fonts: FontInfo[] }).fonts;
			fonts.loaded = true;
		} catch {
			/* the engine is away: keep what we have */
		} finally {
			listing = null;
		}
	})();
	return listing;
}

onDataChange((c) => {
	if (c.what === 'fonts' || c.what === '*' || c.what === 'reset') void loadFonts();
});

let sheet: HTMLStyleElement | null = null;

/** Put every font's `@font-face` rules on the page. Call from an effect. */
export function applyFonts(): void {
	const css = fontFaceCss(fonts.list, fontFileUrl);
	if (!sheet) {
		if (!css) return;
		sheet = document.createElement('style');
		sheet.id = 'jig-fonts';
		document.head.append(sheet);
	}
	if (sheet.textContent !== css) sheet.textContent = css;
}

function put(f: FontInfo): void {
	fonts.list = [...fonts.list.filter((x) => x.id !== f.id), f].sort((a, b) => a.name.localeCompare(b.name));
}

/** A font's files as they were, to add them again when what took them is undone. */
async function kept(f: FontInfo): Promise<{ file: string; blob: Blob }[]> {
	const out = await Promise.all(f.files.map(async (x) => {
		const res = await fetch(fontFileUrl(f.id, x.file));
		return res.ok ? { file: x.file, blob: await res.blob() } : null;
	}));
	return out.filter((x) => x !== null);
}

function upload(blob: Blob, name: string, params: Record<string, string> = {}): Promise<FontInfo | null> {
	const query = new URLSearchParams({ name, ...params });
	return call<FontInfo>('POST', `/api/fonts/upload?${query}`, blob);
}

/** Make a font again as it was: its files, then its metadata. */
async function remake(f: FontInfo, files: { file: string; blob: Blob }[]): Promise<void> {
	for (const [i, x] of files.entries()) await upload(x.blob, x.file, i ? { font: f.key } : { id: f.id });
	const { name, description, catalogue, tags, author, licence, copyright, preview } = f;
	await call('PATCH', `/api/fonts/${f.id}`, { name, description, catalogue, tags, author, licence, copyright, preview });
}

/** What adding a file undoes: the font it made, or the font as it was before. */
async function pushAdded(was: FontInfo | undefined, made: FontInfo, again: () => Promise<unknown>, into: typeof history.into): Promise<void> {
	const before = was ? await kept(was) : [];
	history.push({
		name: t('Add Font'),
		undo: async () => {
			await call('DELETE', `/api/fonts/${made.id}`);
			if (was) await remake(was, before);
		},
		redo: async () => void (await again())
	}, into);
}

/** Add a font file on disk (picked with the file dialog), to its family's font. */
export async function addFontFile(path: string, catalogue: string | null = null, font = ''): Promise<FontInfo | null> {
	const into = history.into;
	const made = await call<FontInfo>('POST', '/api/fonts', { path, catalogue, font });
	if (!made) return null;
	const was = fonts.list.find((x) => x.id === made.id);
	put(made);
	await pushAdded(was, made, () => call('POST', '/api/fonts', { path, catalogue, font, id: made.id }), into);
	return made;
}

/** Add a font file dropped from this computer, to `font` or its family's; `into`, the step of
    several added one after another. */
export async function uploadFont(file: File, catalogue: string | null = null, font = '', into = history.into): Promise<FontInfo | null> {
	const params = { ...(catalogue ? { catalogue } : {}), ...(font ? { font } : {}) };
	const made = await upload(file, file.name, params);
	if (!made) return null;
	const was = fonts.list.find((x) => x.id === made.id);
	put(made);
	await pushAdded(was, made, () => upload(file, file.name, { ...params, id: made.id }), into);
	return made;
}

/** Rename, describe or file a font, an undo step pushed once it's done. */
export async function updateFont(f: FontInfo, change: Partial<FontInfo>, step = t('Change Font')): Promise<FontInfo | null> {
	const into = history.into;
	const was = Object.fromEntries(Object.keys(change).map((k) => [k, f[k as keyof FontInfo] ?? null]));
	const done = await call<FontInfo>('PATCH', `/api/fonts/${f.id}`, change);
	if (!done) return null;
	put(done);
	history.push({
		name: step,
		undo: async () => void (await call('PATCH', `/api/fonts/${f.id}`, was)),
		redo: async () => void (await call('PATCH', `/api/fonts/${f.id}`, change))
	}, into);
	return done;
}

/** Remove one of a font's files; undoing adds it again. */
export async function removeFontFile(f: FontInfo, file: string): Promise<void> {
	const into = history.into;
	const [blob] = await kept({ ...f, files: f.files.filter((x) => x.file === file) });
	const done = await call<FontInfo>('DELETE', `/api/fonts/${f.id}/files/${encodeURIComponent(file)}`);
	if (!done) return;
	put(done);
	history.push({
		name: t('Remove Font File'),
		undo: async () => void (blob && (await upload(blob.blob, file, { font: f.key }))),
		redo: async () => void (await call('DELETE', `/api/fonts/${f.id}/files/${encodeURIComponent(file)}`))
	}, into);
}

/** Delete a font; undoing makes it again with the same id, its files and metadata. */
export async function deleteFont(f: FontInfo): Promise<boolean> {
	const into = history.into;
	const files = await kept(f);
	const done = await call('DELETE', `/api/fonts/${f.id}`);
	if (!done) return false;
	fonts.list = fonts.list.filter((x) => x.id !== f.id);
	history.push({
		name: t('Delete Font'),
		deletes: true,
		undo: () => remake(f, files),
		redo: async () => void (await call('DELETE', `/api/fonts/${f.id}`))
	}, into);
	return true;
}

/* Themes (docs/library/themes.md) as the editor sees them: the list, the built-in ones first,
   and changes as undo steps. The built-in themes can't be changed or deleted, by anyone:
   Duplicate makes one that can. */

import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';

export const THEME_PREFIX = 'theme:';

/** What a theme sets, each section only what differs from JIG Default. */
export const SECTIONS = ['palettes', 'light', 'dark', 'tokens'] as const;
export type Section = (typeof SECTIONS)[number];

export interface ThemeInfo {
	key: string;
	id: string;
	type: 'theme';
	name: string;
	description: string;
	catalogue: string | null;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
	preview: string;
	palettes: Record<string, string>;
	light: Record<string, string>;
	dark: Record<string, string>;
	tokens: Record<string, unknown>;
	/** Shipped with JIG: read-only, so Duplicate makes one to change. */
	built_in: boolean;
	/** When it last changed (ISO); null for a built-in one. */
	updated: string | null;
}

export const themes = $state<{ list: ThemeInfo[]; loaded: boolean }>({ list: [], loaded: false });

export const findTheme = (key: string | null | undefined): ThemeInfo | undefined =>
	themes.list.find((x) => x.key === key || x.id === key);

const call = <T>(method: string, path: string, body?: unknown) => engineCall<T>(method, path, body, { record: 'themes' });

let listing: Promise<void> | null = null;

export function loadThemes(): Promise<void> {
	listing ??= (async () => {
		try {
			const res = await fetch('/api/themes');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			themes.list = ((await res.json()) as { themes: ThemeInfo[] }).themes;
			themes.loaded = true;
		} catch {
			/* the engine is away: keep what we have */
		} finally {
			listing = null;
		}
	})();
	return listing;
}

// Changed anywhere (another area, a node, an undo): the list follows.
onDataChange((c) => {
	if (c.what === 'themes' || c.what === '*' || c.what === 'reset') void loadThemes();
});

function put(made: ThemeInfo): void {
	const others = themes.list.filter((x) => x.id !== made.id);
	const built = others.filter((x) => x.built_in);
	const own = [...others.filter((x) => !x.built_in), made].sort((a, b) => a.name.localeCompare(b.name));
	themes.list = made.built_in ? themes.list : [...built, ...own];
}

/** A theme as it's written back to make it again: its metadata and what it sets. */
function fields(x: ThemeInfo): Record<string, unknown> {
	const { key: _k, type: _t, built_in: _b, updated: _u, ...doc } = JSON.parse(JSON.stringify(x)) as ThemeInfo;
	return doc;
}

/** A new theme, a copy of `from` (a theme's key) or setting nothing; undoing deletes it. A null
    `step` makes none, for a theme the window makes of what it had (`adoptColours`). */
export async function createTheme(data: Record<string, unknown> = {}, step: string | null = t('New Theme')): Promise<ThemeInfo | null> {
	const made = await call<ThemeInfo>('POST', '/api/themes', { name: newName('Theme'), ...data });
	if (!made) return null;
	put(made);
	if (step === null) return made;
	const doc = fields(made);
	history.push({
		name: step,
		undo: async () => void (await call('DELETE', `/api/themes/${made.id}`)),
		redo: async () => void (await call('POST', '/api/themes', doc))
	});
	return made;
}

/** A copy to change, named after it: the built-in themes are changed only this way. */
export function duplicateTheme(x: ThemeInfo): Promise<ThemeInfo | null> {
	return createTheme({ from: x.key, name: newName('{name} Copy', { name: x.name }) }, t('Duplicate Theme'));
}

/** What puts back what `changes` changes: a section's keys as they were (null, unset), a
    section reset whole as it was. */
function undoing(x: ThemeInfo, changes: Record<string, unknown>): Record<string, unknown> {
	const before = fields(x);
	const out: Record<string, unknown> = {};
	for (const [k, v] of Object.entries(changes)) {
		const was = before[k];
		if (!(SECTIONS as readonly string[]).includes(k)) out[k] = was ?? null;
		else if (v === null) out[k] = was;
		else out[k] = Object.fromEntries(Object.keys(v as object).map((n) => [n, (was as Record<string, unknown>)[n] ?? null]));
	}
	return out;
}

/** Change a theme: its name and metadata, or what it sets, each section's keys set over what it
    has (null puts one back to JIG Default's). Undoing puts back what it was. */
export async function updateTheme(x: ThemeInfo, changes: Record<string, unknown>, step = t('Change Theme')): Promise<ThemeInfo | null> {
	const into = history.into;
	const undo = undoing(x, changes);
	const done = await call<ThemeInfo>('PATCH', `/api/themes/${x.id}`, changes);
	if (!done) {
		void loadThemes();
		return null;
	}
	put(done);
	history.push({
		name: step,
		undo: async () => void (await call('PATCH', `/api/themes/${x.id}`, undo)),
		redo: async () => void (await call('PATCH', `/api/themes/${x.id}`, changes))
	}, into);
	return done;
}

/** Delete a theme; undoing makes it again with the same id. `first`: what's waited for before
    it's deleted, the sites using it set to none (`sites/site-uses.ts`). */
export async function deleteTheme(x: ThemeInfo, first?: Promise<unknown>): Promise<boolean> {
	const into = history.into;
	const doc = fields(x);
	await first;
	const done = await call('DELETE', `/api/themes/${x.id}`);
	if (!done) return false;
	themes.list = themes.list.filter((y) => y.id !== x.id);
	history.push({
		name: t('Delete Theme'),
		deletes: true,
		undo: async () => void (await call('POST', '/api/themes', doc)),
		redo: async () => void (await call('DELETE', `/api/themes/${x.id}`))
	}, into);
	return true;
}

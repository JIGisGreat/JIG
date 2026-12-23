/* The window's theme (docs/editors/preferences/themes.md): the one Preferences picks, put over the
   design system's own variables as a style sheet of its own (`themeCss`), on both sides. A copy of
   it is kept in this browser's storage and put on the page as this module loads, so the window
   is drawn in it before the layout and the themes load. `data-look` on <html> changes with it, so
   what reads the tokens (charts, `lookKey`) reads them again. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { createTheme, findTheme, themes } from '#lib/editors/theme/themes.svelte.ts';
import { themeCss, type ThemeValues } from '#lib/editors/theme/theme-css.ts';
import { appearance } from './appearance.svelte.ts';
import classic from '../../../engine/jig/themes/built_in/jig-classic.json' with { type: 'json' };

const STORAGE = 'jig-theme';
let sheet: HTMLStyleElement | null = null;

/** A short hash of the CSS, for `data-look`. */
function hash(text: string): string {
	let h = 5381;
	for (let i = 0; i < text.length; i++) h = ((h << 5) + h + text.charCodeAt(i)) | 0;
	return (h >>> 0).toString(36);
}

function put(css: string): void {
	sheet ??= document.getElementById(STORAGE) as HTMLStyleElement | null;
	if (!sheet) {
		sheet = document.createElement('style');
		sheet.id = STORAGE;
		document.head.append(sheet);
	}
	if (sheet.textContent === css) return;
	sheet.textContent = css;
	if (css) document.documentElement.setAttribute('data-look', hash(css));
	else document.documentElement.removeAttribute('data-look');
}

/** The palettes picked before themes, as a theme: over JIG Classic's, JIG Default's look then. */
function colours(): ThemeValues {
	const { primary, accent } = appearance;
	return { palettes: { ...classic.palettes, ...(primary && { primary }), ...(accent && { accent }) }, light: classic.light };
}

/** What the window shows: the theme picked, or the palettes picked before themes until they're
    one; null is JIG Default, undefined not known until the themes load. */
function shown(): ThemeValues | null | undefined {
	if (appearance.primary || appearance.accent) return colours();
	if (!appearance.theme_id) return null;
	if (!themes.loaded) return undefined;
	// One deleted shows JIG Default, and its own again if the delete is undone.
	return findTheme(appearance.theme_id) ?? null;
}

/** Put the theme on the page, and keep a copy for the next load. Call from an effect. */
export function applyAppTheme(): void {
	const theme = shown();
	if (theme === undefined) return;
	const css = theme ? themeCss(theme) : '';
	put(css);
	try {
		localStorage.setItem(STORAGE, css);
	} catch {
		/* storage is off: the window is drawn in JIG Default until the themes load */
	}
}

let adopting = false;

/** The primary and accent picked before themes, made a theme of their own and picked, or one
    of the user's setting just those, if there's one. Not an undo step: the window looked this
    way already. Call once the layout and the themes have loaded. */
export async function adoptColours(): Promise<void> {
	if (adopting || !themes.loaded || !(appearance.primary || appearance.accent)) return;
	adopting = true;
	try {
		const look = colours();
		const sorted = (s: Record<string, unknown> | undefined) => JSON.stringify(Object.entries(s ?? {}).sort());
		const same = (x: ThemeValues) =>
			sorted(x.palettes) === sorted(look.palettes) && sorted(x.light) === sorted(look.light) && ![x.dark, x.tokens].some((s) => s && Object.keys(s).length);
		const made = themes.list.find((x) => !x.built_in && same(x)) ?? (await createTheme({ name: t('My Colours'), ...look }, null));
		if (!made) return;
		appearance.theme_id = made.id;
		appearance.primary = null;
		appearance.accent = null;
	} finally {
		adopting = false;
	}
}

// Before the layout loads: this browser's copy.
if (typeof localStorage !== 'undefined') {
	try {
		const css = localStorage.getItem(STORAGE);
		if (css) put(css);
	} catch {
		/* storage is off */
	}
}

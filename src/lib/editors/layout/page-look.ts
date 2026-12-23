/* A layout's theme on its page (docs/editors/layout-editor/pages.md#its-theme): what isn't a widget
   is drawn in its own theme and side, whatever the window's, on the canvas, in the page strip,
   while presenting and on the print page, as the Theme Editor's gallery is drawn in the theme it
   edits (`themeStyle`). One with none, or whose theme is gone, is drawn in JIG Default; a Page
   Template with none takes its page's. */

import { designBase } from '#lib/editors/theme/design-base.ts';
import { themeStyle } from '#lib/editors/theme/theme-css.ts';
import { findTheme, THEME_PREFIX, type ThemeInfo } from '#lib/editors/theme/themes.svelte.ts';
import { sidePreview } from './side-preview.svelte.ts';

export type Side = 'light' | 'dark';

/** What a layout says of its look: a theme's key (null for none) and its side; a site's can be
    both (docs/library/sites/publishing-basics.md#light-and-dark). */
export interface Look {
	theme?: string | null;
	side?: Side | 'both';
}

/** The side a look is drawn on here: a site's on both, the side the Layout Editor shows. */
export const shownSide = (side: Look['side']): Side => (side === 'both' ? (sidePreview.dark ? 'dark' : 'light') : (side ?? 'light'));

export const DEFAULT_THEME_KEY = `${THEME_PREFIX}jig-default`;

/** Each theme's style on each side, kept while the theme is the same object: the list is made
    again when a theme changes, so a changed one is worked out again. */
const made = new WeakMap<ThemeInfo, Partial<Record<Side, string>>>();
const plain: Partial<Record<Side, string>> = {};

function styleOf(theme: ThemeInfo | undefined, side: Side): string {
	const kept = theme ? (made.get(theme) ?? {}) : plain;
	if (theme && !made.has(theme)) made.set(theme, kept);
	return (kept[side] ??= themeStyle(theme ?? {}, side, designBase()));
}

/** A page's inline style for its theme: its own, or JIG Default's, on its side. */
export function pageLook(look: Look | undefined): string {
	const theme = findTheme(look?.theme || DEFAULT_THEME_KEY) ?? findTheme(DEFAULT_THEME_KEY);
	return styleOf(theme, shownSide(look?.side));
}

/** A Document Template's style over its page's: its own theme's, or none, so it takes the page's. */
export function templateLook(look: Look | undefined): string {
	return look?.theme ? pageLook(look) : '';
}

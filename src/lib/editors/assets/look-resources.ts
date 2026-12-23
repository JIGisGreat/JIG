/* Themes and fonts as resources (docs/editors/resource-manager.md): always assets, a built-in
   theme read only. */

import { kindOf } from '#lib/app/kinds.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { loadFonts, type FontInfo } from '#lib/editors/theme/fonts.svelte.ts';
import { loadThemes, type ThemeInfo } from '#lib/editors/theme/themes.svelte.ts';
import type { Resource } from './resources.svelte.ts';

/** Read the themes and the fonts again. */
export const loadLooks = (): Promise<unknown> => Promise.all([loadThemes(), loadFonts()]);

export function themeResource(x: ThemeInfo): Resource {
	return {
		key: x.key,
		kind: 'theme',
		name: x.name,
		catalogue: x.catalogue ?? null,
		description: x.description ?? '',
		asset: true,
		icon: kindOf('theme').icon,
		sub: x.built_in ? t('Theme · Built In') : t('Theme'),
		tags: x.tags ?? [],
		author: x.author ?? '',
		preview: x.preview || undefined,
		updated: x.updated ?? '',
		locked: x.built_in,
		theme: x
	};
}

/** A font, with how many files it has under its name. */
export function fontResource(x: FontInfo): Resource {
	return {
		key: x.key,
		kind: 'font',
		name: x.name,
		catalogue: x.catalogue ?? null,
		description: x.description ?? '',
		asset: true,
		icon: kindOf('font').icon,
		sub: t(['Font · {n} file', 'Font · {n} files'], { n: x.files.length }),
		tags: x.tags ?? [],
		author: x.author ?? '',
		preview: x.preview || undefined,
		updated: x.updated ?? '',
		font: x
	};
}

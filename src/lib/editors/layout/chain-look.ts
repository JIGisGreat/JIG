/* A page's look drawn through the Web Templates around it
   (docs/library/sites/building-a-site.md#templates-in-templates), for the Layout Editor's canvas
   and the publish page alike: levels outermost first, the page (or the template being edited, or a
   post's) last. */

import type { WidgetInstance } from './instance.svelte.ts';
import { overTemplate, pageEffects, pagePicture, widgetStyle } from './layout-style.ts';
import type { FixedPicture } from './background.ts';
import type { EffectLayer } from '#lib/app/effect-layers.ts';
import type { Look } from './page-look.ts';

/** Each level's Background and Padding over the one around it: a level in its template's slots
    has its Padding there (`slotted`, by level: whether the level around it has slots), so only
    the outermost's pads the whole page. */
export function chainStyle(levels: WidgetInstance[], slotted: (i: number) => boolean): string {
	let style = '';
	levels.forEach((l, i) => {
		const own = widgetStyle((id) => l.surface(id), i === 0 || !slotted(i - 1), 'flows');
		style = i === 0 ? own : overTemplate(style, own);
	});
	return style;
}

/** The effects of the innermost level that sets any. */
export const chainEffects = (levels: WidgetInstance[]): EffectLayer[] => {
	const inner = [...levels].reverse();
	return pageEffects(inner[0], ...inner.slice(1));
};

/** The Fixed picture of the innermost level whose Background is set, if it's one: drawn as a
    layer kept in the window (./layout-style.ts' `pagePicture`). */
export const chainPicture = (levels: WidgetInstance[]): FixedPicture | null => {
	const inner = [...levels].reverse();
	return pagePicture(inner[0], ...inner.slice(1));
};

/** The theme it's drawn in: the innermost level's that sets one, else `fallback` (the site's, or
    the innermost's none). */
export function chainTheme(looks: (Look | undefined)[], fallback?: Look): Look | undefined {
	for (let i = looks.length - 1; i >= 0; i--) if (looks[i]?.theme) return looks[i];
	return fallback ?? looks[looks.length - 1];
}

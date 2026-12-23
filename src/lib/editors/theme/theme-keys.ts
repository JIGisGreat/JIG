/* What a theme sets and JIG Default's values (docs/library/themes.md#what-a-theme-sets): the
   engine's own table, `engine/jig/themes/keys.json`, which `npm run check` holds to the doc and
   to the design system's CSS, read here so the Theme Editor offers the same keys. A kind of
   control's colours are `<kind>-<part>`, the same on both sides, and its roundness a token
   (docs/library/themes.md#controls), as the engine expands them. */

import keys from '../../../../engine/jig/themes/keys.json' with { type: 'json' };

/** Each role's palette. */
export const DEFAULT_PALETTES: Record<string, string> = keys.palettes;
/** The palettes a role or a shade can be drawn from. */
export const SHADES: string[] = keys.shades;
/** Each kind of control's parts and their colours. */
export const WIDGETS: Record<string, Record<string, string>> = keys.widgets;
/** The kinds without a roundness, whose shape the browser draws (a scroll bar). */
export const UNROUNDED = new Set<string>(keys.unrounded);
/** The colours a kind's may follow (`@bg-surface`): those that aren't a kind's. */
export const BASE_COLOURS = new Set(Object.keys(keys.colours));
/** Each colour's light and dark values, a kind's too. */
export const DEFAULT_COLOURS: Record<string, [string, string]> = {
	...(keys.colours as Record<string, string[]> as Record<string, [string, string]>),
	...Object.fromEntries(Object.entries(WIDGETS).flatMap(([kind, parts]) => Object.entries(parts).map(([part, v]) => [`${kind}-${part}`, [v, v]])))
};
/** Each token's value, a kind's roundness too. */
export const DEFAULT_TOKENS: Record<string, unknown> = {
	...keys.tokens,
	...Object.fromEntries(Object.keys(WIDGETS).filter((kind) => !UNROUNDED.has(kind)).map((kind) => [`${kind}-roundness`, 1]))
};

/** A palette's steps; `neutral` has 0 and 1000 too. */
export const STEPS = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950];
export const stepsOf = (palette: string): number[] => (palette === 'neutral' ? [0, ...STEPS, 1000] : STEPS);

/** A palette's shade as CSS. The Neutral palette's are named apart from the role drawn from a
    palette, `--primitive-neutral-*` (`styles/colours/primitives/neutral.css`). */
export const paletteShade = (palette: string, step: number): string => `var(--primitive-${palette === 'neutral' ? 'neutral-palette' : palette}-${step})`;

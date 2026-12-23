/* A theme as CSS (docs/library/themes.md#saved-as): what it sets as the design system's own
   variables, over the design system's: each palette's shades, each colour on its side and each
   token, a scale's steps following its base and factor as the CSS already makes them. Run by
   `npm run test:editor`.

   A theme is the user's or an agent's data, so only what reads as a value is written: anything
   else is left out, as if the theme didn't set it, rather than written into the page's CSS.

   The design system sets a colour's light side on `:root` and `:root[data-theme="light"]`, and
   its dark side as `--colour-<name>-dark`, which the dark blocks (the system's, and
   `[data-theme="dark"]`) put in its place (`styles/colours/semantic/`). The rules here are the
   same, each with `:root` doubled so they're above the design system's whatever order the page
   loads them in, and a colour set on the light side put back to the dark one in the dark blocks,
   since the doubled light rule is above the design system's dark ones too.

   A kind of control's colours (docs/library/themes.md#controls) are declared once, on `:root`,
   mostly following one of the others (`var(--colour-bg-surface)`), so they're the same on both
   sides: a theme's dark one goes in the dark blocks themselves, and a light one is put back to
   the dark one there, the theme's or JIG Default's. Only a kind's colour may follow another, and
   only one that isn't a kind's, so none follows itself round. */

import { BASE_COLOURS, DEFAULT_COLOURS, paletteShade } from './theme-keys.ts';

/** What a theme sets, as it's saved: each section only what differs from JIG Default. */
export interface ThemeValues {
	palettes?: Record<string, unknown>;
	light?: Record<string, unknown>;
	dark?: Record<string, unknown>;
	tokens?: Record<string, unknown>;
}

const STEPS = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950];
const KEY = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/;
const SHADE = /^([a-z]+)-(\d{1,4})(?:\/(\d{1,3}))?$/;
const FOLLOWS = /^@([a-z][a-z0-9-]*)(?:\/(\d{1,3}))?$/;
const HEX = /^#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$/;
/** A font's name: nothing that could end the value or the rule. */
const FONT = /^[^"'`\\{}()<>;:@/*!\n\r]+$/u;
const GENERIC: Record<string, string> = { display: 'sans-serif', body: 'sans-serif', mono: 'monospace', quote: 'serif' };
const REM = new Set(['radius-base', 'space-base', 'font-size-base']);

/** A kind of control's colour, rather than one of the design system's own. */
export const isWidgetColour = (key: string) => key in DEFAULT_COLOURS && !BASE_COLOURS.has(key);

const ROOT = ':root:root';
const LIGHT = `${ROOT}, ${ROOT}[data-theme="light"]`;
const SYSTEM_DARK = `${ROOT}:not([data-theme="light"])`;
const DARK = `${ROOT}[data-theme="dark"]`;

const number = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const entries = (section: Record<string, unknown> | undefined) =>
	Object.entries(section && typeof section === 'object' ? section : {}).filter(([k]) => KEY.test(k));

const at = (css: string, opacity: string | undefined) =>
	opacity === undefined ? css : Number(opacity) <= 100 ? `color-mix(in srgb, ${css} ${Number(opacity)}%, transparent)` : null;

/** A colour as CSS: a shade (`slate-300`, `primary-600`), at an opacity (`neutral-900/50`), or
    hex; for a kind of control's (`key`), another colour followed (`@bg-surface`, at an opacity
    too). Null for anything else. */
export function colourCss(v: unknown, key = ''): string | null {
	if (typeof v !== 'string') return null;
	if (HEX.test(v)) return v;
	const follows = v.match(FOLLOWS);
	if (follows) return isWidgetColour(key) && BASE_COLOURS.has(follows[1]) ? at(`var(--colour-${follows[1]})`, follows[2]) : null;
	const m = v.match(SHADE);
	return m ? at(`var(--primitive-${m[1]}-${m[2]})`, m[3]) : null;
}

/** A font family's names, given as a list or as text separated by commas. */
function families(v: unknown): string[] | null {
	const names = (Array.isArray(v) ? v : typeof v === 'string' ? v.split(',') : null)?.map((n) => (typeof n === 'string' ? n.trim() : ''));
	return names?.length && names.every((n) => n && FONT.test(n)) ? names : null;
}

/** A token as CSS, by its key. Null for a value that isn't one. */
export function tokenCss(key: string, v: unknown): string | null {
	if (REM.has(key)) return number(v) ? `${v}rem` : null;
	if (key.endsWith('-factor')) return number(v) ? String(v) : null;
	if (key.startsWith('border-width-')) return number(v) ? `${v}px` : null;
	if (key.endsWith('-roundness')) return number(v) && v >= 0 ? String(v) : null;
	if (key.startsWith('font-family-')) {
		const names = families(v);
		const generic = GENERIC[key.slice('font-family-'.length)];
		return names && generic ? [...names.map((n) => `"${n}"`), generic].join(', ') : null;
	}
	if (key.startsWith('shadow-')) {
		if (!v || typeof v !== 'object' || Array.isArray(v)) return null;
		const s = v as Record<string, unknown>;
		const px = ['x', 'y', 'blur', 'spread'].map((k) => s[k] ?? 0);
		if (!px.every(number)) return null;
		return `${key === 'shadow-inner' ? 'inset ' : ''}${px.map((n) => `${n}px`).join(' ')} var(--colour-bg-shadow)`;
	}
	return null;
}

const block = (selector: string, lines: string[]) => (lines.length ? `${selector} {\n${lines.map((l) => `\t${l}\n`).join('')}}\n` : '');

/** A theme's declarations, by where they go: on the root (palettes, tokens, the dark side), on
    the light side, and on the dark side: those that put a light colour back to its dark one,
    and a kind of control's dark colours. */
export function themeLines(theme: ThemeValues): { root: string[]; light: string[]; back: string[] } {
	const root: string[] = [];
	for (const [role, palette] of entries(theme.palettes)) {
		if (typeof palette !== 'string' || !KEY.test(palette) || (palette === role && role !== 'neutral')) continue;
		for (const step of STEPS) root.push(`--primitive-${role}-${step}: ${paletteShade(palette, step)};`);
	}
	for (const [key, v] of entries(theme.tokens)) {
		const css = tokenCss(key, v);
		if (css) root.push(`--${key}: ${css};`);
	}
	const back: string[] = [];
	const dark = new Map<string, string>();
	for (const [key, v] of entries(theme.dark)) {
		const css = colourCss(v, key);
		if (!css) continue;
		if (isWidgetColour(key)) dark.set(key, css);
		else root.push(`--colour-${key}-dark: ${css};`);
	}
	const light: string[] = [];
	for (const [key, v] of entries(theme.light)) {
		const css = colourCss(v, key);
		if (!css) continue;
		light.push(`--colour-${key}: ${css};`);
		if (!isWidgetColour(key)) back.push(`--colour-${key}: var(--colour-${key}-dark);`);
		else if (!dark.has(key)) back.push(`--colour-${key}: ${colourCss(DEFAULT_COLOURS[key][1], key)};`);
	}
	for (const [key, css] of dark) back.push(`--colour-${key}: ${css};`);
	return { root, light, back };
}

/** The CSS that puts a theme over the design system's own; empty for one that sets nothing. */
export function themeCss(theme: ThemeValues): string {
	const { root, light, back } = themeLines(theme);
	const system = block(SYSTEM_DARK, back);
	return [
		block(ROOT, root),
		block(LIGHT, light),
		system && `@media (prefers-color-scheme: dark) {\n${system}}\n`,
		block(DARK, back)
	].join('');
}

/** The design system's own declarations that one element redeclares to be drawn in another
    theme than the window's (`design-base.ts`): those on the root a theme sets or that are made
    of others, and each side's colours. */
export interface DesignBase {
	root: [string, string][];
	light: [string, string][];
	dark: [string, string][];
}

/** A theme on one element, on one side, whatever the window's is, as an inline style: the design
    system's own declarations again, so what's made of others is made of this element's, then the
    theme's over them. The Theme Editor's gallery is drawn in it. */
export function themeStyle(theme: ThemeValues, side: 'light' | 'dark', base: DesignBase): string {
	const { root, light, back } = themeLines(theme);
	const own = [...base.root, ...base[side]].map(([name, value]) => `${name}: ${value};`);
	return [...own, ...root, ...(side === 'light' ? light : back), `color-scheme: ${side};`].join(' ');
}

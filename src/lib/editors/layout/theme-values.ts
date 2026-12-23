/* The theme's look for a component (docs/editors/layout-editor/layout.md#the-themes-value): what
   its Padding, Background, Corners, Border and Shadow are while they're the theme's (`THEME`), and
   which colour its Colour or Border Colour's Normal is, read from where the Layout Editor draws
   it, so it's the page's own theme and the component's own kind of control. Its inline look is
   taken off for one read and put back before anything is drawn, and the scale's steps are read
   beside it, so the value is named as its step (MD) when it's one, in pixels when it isn't, and a
   colour by the Theme Editor's name for it. A read is a look at the page's styles, made once per
   selection or change, never per field. */

import { locale, t } from '#lib/i18n/i18n.svelte.ts';
import { cssHexes } from '#lib/utils/css_colour.ts';
import { COLOUR_GROUPS, ROLES } from '#lib/editors/theme/theme-fields.ts';
import type { Choice, PropDesc } from './components.ts';
import { backgroundColour, THEME } from './layout.ts';
import { SURFACE_MARK } from './layout-style.ts';

/** What the theme gives a property: its value named, for a colour its swatch, and the option
    that's the theme's when it isn't Theme (a Colour's Normal). */
export interface ThemeValue {
	label: string;
	swatch?: string;
	value?: string;
}

export type ThemeValues = Partial<Record<string, ThemeValue>>;

/** The properties a theme gives a value, the CSS each is drawn with, and its step's token. */
const CSS: Record<string, string> = { padding: 'padding', background: 'background', radius: 'border-radius', border: 'border', shadow: 'box-shadow' };

function token(prop: string, v: string): string {
	if (prop === 'padding') return `var(--space-${v})`;
	if (prop === 'radius') return `var(--radius-${v})`;
	if (prop === 'border') return `var(--border-width-${v})`;
	if (prop === 'shadow') return `var(--shadow-${v})`;
	return backgroundColour(v);
}

/** An option's values that are steps: not the theme's, None, Custom or a picture. */
const steps = (options: Choice[] = []) => options.filter((o) => ![THEME, 'none', 'custom', 'picture'].includes(o.value));

const px = (v: string) => Number.parseFloat(v) || 0;
const num = (n: number) => Number(n.toFixed(1)).toLocaleString(locale());

/** Four sides' or corners' lengths as one, CSS's shorthand: `8` or `8, 12`. */
function sides(values: string[]): string {
	const [a, b, c, d] = values.map(px);
	const short = a === b && b === c && c === d ? [a] : a === c && b === d ? [a, b] : [a, b, c, d];
	return t('{size} px', { size: short.map(num).join(', ') });
}

/** The component's own look, with its inline Layout taken off: as the theme draws it. */
function bare(el: HTMLElement) {
	const before = el.getAttribute('style');
	for (const p of Object.values(CSS)) el.style.removeProperty(p);
	const cs = getComputedStyle(el);
	const got = {
		padding: [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft],
		radius: [cs.borderTopLeftRadius, cs.borderTopRightRadius, cs.borderBottomRightRadius, cs.borderBottomLeftRadius],
		border: cs.borderTopStyle === 'none' || cs.borderTopStyle === 'hidden' ? '0px' : cs.borderTopWidth,
		shadow: cs.boxShadow,
		colour: cs.backgroundColor,
		image: cs.backgroundImage
	};
	if (before === null) el.removeAttribute('style');
	else el.setAttribute('style', before);
	return got;
}

/** The scale's steps as the page draws them, read in one look: each option's length by index. */
function scale(within: Element, props: PropDesc[]): Record<string, string[]> {
	const lists = props.filter((p) => p.id !== 'background').map((p) => [p.id, steps(p.options)] as const);
	const n = Math.max(0, ...lists.map(([, l]) => l.length));
	const probes = Array.from({ length: n }, (_, i) => {
		const s = document.createElement('span');
		s.style.display = 'none';
		s.style.borderTopStyle = 'solid';
		for (const [id, l] of lists) {
			const v = l[i]?.value;
			if (!v) continue;
			if (id === 'padding') s.style.paddingLeft = token(id, v);
			else if (id === 'radius') s.style.borderTopLeftRadius = token(id, v);
			else if (id === 'border') s.style.borderTopWidth = token(id, v);
			else if (id === 'shadow') s.style.boxShadow = token(id, v);
		}
		return s;
	});
	within.append(...probes);
	const out: Record<string, string[]> = {};
	for (const [id, l] of lists) {
		out[id] = l.map((_, i) => {
			const cs = getComputedStyle(probes[i]);
			return id === 'padding' ? cs.paddingLeft : id === 'radius' ? cs.borderTopLeftRadius : id === 'border' ? cs.borderTopWidth : cs.boxShadow;
		});
	}
	for (const p of probes) p.remove();
	return out;
}

/** A length named as its step when it's one, else in pixels; 0 is None. */
function named(value: string, p: PropDesc, at: string[] | undefined): string {
	if (px(value) === 0 && !/[1-9]/.test(value)) return t('None');
	const i = at?.findIndex((s) => s === value || (s.endsWith('px') && Math.abs(px(s) - px(value)) < 0.05)) ?? -1;
	return i >= 0 ? steps(p.options)[i].label : value.endsWith('px') ? t('{size} px', { size: num(px(value)) }) : value;
}

/** What the theme gives each of `props` (those with a Theme choice, and the colours whose Normal
    is the theme's) of the component drawn in `box` (its `.wn`), on its marked surface when it has
    one. */
export function themeValues(box: HTMLElement, props: PropDesc[]): ThemeValues {
	const out: ThemeValues = {};
	colourValues(box, props, out);
	const mine = props.filter((p) => CSS[p.id] && p.options?.some((o) => o.value === THEME));
	if (!mine.length) return out;
	const el = box.querySelector<HTMLElement>(`[style*="${SURFACE_MARK.split(':')[0]}"]`) ?? box;
	const got = bare(el);
	const within = el.parentElement ?? el;
	const at = scale(within, mine);
	for (const p of mine) {
		if (p.id === 'padding') {
			const [a] = got.padding;
			out.padding = { label: got.padding.every((v) => v === a) ? named(a, p, at.padding) : sides(got.padding) };
		} else if (p.id === 'radius') {
			const [a] = got.radius;
			out.radius = { label: got.radius.every((v) => v === a) ? named(a, p, at.radius) : sides(got.radius) };
		} else if (p.id === 'border') out.border = { label: named(got.border, p, at.border) };
		else if (p.id === 'shadow') {
			const i = at.shadow?.indexOf(got.shadow) ?? -1;
			out.shadow = { label: got.shadow === 'none' ? t('None') : i >= 0 ? steps(p.options)[i].label : t('Its Own') };
		} else if (p.id === 'background') {
			const colours = steps(p.options);
			const [own, ...theirs] = cssHexes([got.colour, ...colours.map((o) => token('background', o.value))], within);
			const i = theirs.indexOf(own);
			const clear = own.endsWith('00');
			out.background = got.image !== 'none'
				? { label: t('Picture') }
				: { label: clear ? t('None') : i >= 0 ? colours[i].label : t('Its Own'), swatch: clear ? undefined : own };
		}
	}
	return out;
}

// ── Colours ───────────────────────────────────────────────────────────────────

/** A colour property whose value at first is the theme's own colour (a Text's, an Icon's or a
    button's Colour, Normal, and Border Colour's): that value, and the theme's colour it draws, a
    Theme Editor key, or for a button its own, read from it. Another's (a Spinner's, Accent at
    first) is a colour like the rest. */
const COLOURS: Record<string, { value: string; key?: string }> = {
	colour: { value: 'primary', key: 'text-primary' },
	border: { value: 'default', key: 'border-default' },
	fill: { value: 'primary' }
};

const colourOf = (p: PropDesc) => (p.edit && COLOURS[p.edit]?.value === p.default ? COLOURS[p.edit] : undefined);

/** The Theme Editor's name for one of its colours. */
const nameOf = (key: string) => COLOUR_GROUPS.flatMap((g) => g.fields).find((f) => f.key === key)?.label() ?? key;

/** What a button is drawn in while its Colour is Normal, its own colour taken off for the read: a
    solid one's fill, another's text. */
function buttonColour(box: HTMLElement): string | undefined {
	const button = box.querySelector<HTMLElement>('.btn-solid, .btn-outline, .btn-ghost');
	if (!button) return undefined;
	const own = box.querySelector('.is-coloured');
	own?.classList.remove('is-coloured');
	const got = button.classList.contains('btn-solid') ? getComputedStyle(button).backgroundColor : getComputedStyle(button).color;
	own?.classList.add('is-coloured');
	return got;
}

/** Each colour property's Normal, named and swatched as the page draws it, in one look. */
function colourValues(box: HTMLElement, props: PropDesc[], out: ThemeValues) {
	const mine = props.map((p) => [p, colourOf(p)] as const).filter((x): x is [PropDesc, { value: string; key?: string }] => !!x[1]);
	if (!mine.length) return;
	const button = mine.some(([, c]) => !c.key) ? buttonColour(box) : undefined;
	const css = mine.map(([, c]) => (c.key ? `var(--colour-${c.key})` : (button ?? 'transparent')));
	const roles = ROLES.filter((r) => r.key !== 'neutral');
	const hexes = cssHexes([...css, ...roles.map((r) => `var(--colour-${r.key})`)], box);
	const theirs = hexes.slice(mine.length);
	mine.forEach(([p, c], i) => {
		const own = hexes[i];
		if (c.key) out[p.id] = { label: nameOf(c.key), swatch: own, value: c.value };
		else if (button) {
			const r = theirs.indexOf(own);
			out[p.id] = { label: r >= 0 ? roles[r].label() : t('Its Own'), swatch: own, value: c.value };
		}
	});
}

/** A colour's swatch for its theme's option, for `ColourField`. */
export const themeSwatch = (v: ThemeValue | undefined) => (v?.swatch ? { value: v.value ?? THEME, swatch: v.swatch } : undefined);

/** A property's options with its Theme named by what the theme gives it: `MD (Theme)`, a
    Colour's Normal `Text (Theme)`. */
export function withTheme(p: PropDesc, values: ThemeValues): Choice[] | undefined {
	const v = values[p.id];
	const theirs = v?.value ?? THEME;
	if (!v || !p.options?.some((o) => o.value === theirs)) return p.options;
	return p.options.map((o) => (o.value === theirs ? { value: theirs, label: t('{value} (Theme)', { value: v.label }) } : o));
}

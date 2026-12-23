/* Layout (docs/editors/layout-editor/layout.md): what every component takes besides its own
   properties, in the sidebar's Layout section, and the widget's own Background and Padding. Sizes
   are the design system's scales (spacing, radius, shadow, aspect ratio) or Custom; colours are
   the theme's, named, or the user's own (./colours.ts); a Background is ./background.ts' one shape.
   Drawn as CSS by ./layout-style.ts. */

import { MAX_BLUR } from '#lib/app/picture-look.ts';
import type { Binding } from '#lib/graph/bindings.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { FILLED } from './action-controls.ts';
import { BACKGROUND_PROPS, BACKGROUNDS } from './background.ts';
import { isOwn } from './colours.ts';
import type { Choice, PropDesc } from './components.ts';

export { BACKGROUNDS, backgroundColour } from './background.ts';

const choices = (...pairs: [string, () => string][]): Choice[] => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

const SCALE = ['3xs', '2xs', 'xs', 'sm', 'md', 'lg', 'xl', '2xl', '3xl'];

/** The spacing scale, for Padding, Margin and a container's Gap; Custom is in pixels. */
export const SPACES = choices(['none', () => t('None')], ...SCALE.map((s): [string, () => string] => [s, () => s.toUpperCase()]), ['custom', () => t('Custom')]);

const RADII = choices(['none', () => t('None')], ['xs', () => t('XS')], ['sm', () => t('SM')], ['md', () => t('MD')], ['lg', () => t('LG')], ['xl', () => t('XL')], ['2xl', () => t('2XL')], ['pill', () => t('Pill')], ['custom', () => t('Custom')]);
const SHADOWS = choices(['none', () => t('None')], ['xs', () => t('XS')], ['sm', () => t('SM')], ['md', () => t('MD')], ['lg', () => t('LG')], ['xl', () => t('XL')], ['2xl', () => t('2XL')], ['inner', () => t('Inner')]);
const BORDERS = choices(['none', () => t('None')], ['sm', () => t('Thin')], ['md', () => t('Medium')], ['lg', () => t('Thick')]);

/** The aspect-ratio tokens, width over height, by name; an Image's too. */
export const ASPECT: Record<string, number> = {
	square: 1, '3-2': 3 / 2, '4-3': 4 / 3, '4-5': 4 / 5, '16-9': 16 / 9, '9-16': 9 / 16, widescreen: 1.85, anamorphic: 2.39, imax: 1.43
};

const ASPECT_LABELS = choices(
	['square', () => t('Square')], ['3-2', () => '3:2'], ['4-3', () => '4:3'], ['4-5', () => '4:5'], ['16-9', () => '16:9'], ['9-16', () => '9:16'],
	['widescreen', () => t('Widescreen (1.85:1)')], ['anamorphic', () => t('Anamorphic (2.39:1)')], ['imax', () => t('IMAX (1.43:1)')]
);

/** An Aspect Ratio's menu: `none` first, as it's named where it's used. */
export const aspects = (none: () => string): Choice[] => [{ value: 'auto', get label() { return none(); } }, ...ASPECT_LABELS, { value: 'custom', get label() { return t('Custom'); } }];

/** Width over height: a token's, or typed (`5:4`, `5/4`, `1.25`, and the old `4:3`); 0 for none. */
export function ratioOf(v: string, custom = ''): number {
	if (v === 'custom') v = custom;
	if (ASPECT[v]) return ASPECT[v];
	const [w, h = 1] = v.trim().split(/\s*[:/]\s*/).map(Number);
	const r = w / h;
	return Number.isFinite(r) && r > 0 ? r : 0;
}

export const BORDER_COLOURS = choices(['default', () => t('Normal')], ['strong', () => t('Strong')], ['accent', () => t('Accent')], ['success', () => t('Success')], ['warning', () => t('Warning')], ['error', () => t('Error')]);

const BORDER: Record<string, string> = {
	default: 'var(--colour-border-default)',
	strong: 'var(--colour-border-strong)',
	accent: 'var(--colour-accent)',
	success: 'var(--colour-feedback-success)',
	warning: 'var(--colour-feedback-warning)',
	error: 'var(--colour-feedback-error)'
};

export const borderColour = (v: string): string => (isOwn(v) ? v.trim() : (BORDER[v] ?? BORDER.default));

/** Where it sits in what holds it: one of nine points, or as its container aligns it; to fill
    it is its Width's and Height's Fill. */
const PLACES = choices(
	['auto', () => t('As Its Container Aligns')],
	['top-left', () => t('Top Left')], ['top', () => t('Top')], ['top-right', () => t('Top Right')],
	['left', () => t('Left')], ['center', () => t('Centre')], ['right', () => t('Right')],
	['bottom-left', () => t('Bottom Left')], ['bottom', () => t('Bottom')], ['bottom-right', () => t('Bottom Right')]
);

/** What's too big for its box (a Markdown's long text at a Fill or Fixed height): shown past it,
    scrolled within it, or cut off at its edge. */
const OVERFLOWS = choices(['visible', () => t('Visible')], ['scroll', () => t('Scroll')], ['hidden', () => t('Hidden')]);

/** The controls drawn in a compact form when asked; every other control has one form. */
export const COMPACT_FORM = new Set([
	'textfield', 'textarea', 'password', 'code', 'phone', 'number', 'counter', 'slider', 'range', 'rating',
	'switch', 'checkboxes', 'choice', 'select', 'multiselect', 'tags', 'date', 'time', 'calendar', 'search'
]);

/** `desc` with `changes`, its getters kept as getters (a spread would read them once, in the
    language shown then); a change to `undefined` leaves that key out. */
export function keeping<T extends object>(desc: T, changes: Partial<T>): T {
	const out = Object.defineProperties({}, Object.getOwnPropertyDescriptors(desc)) as T;
	for (const [k, v] of Object.entries(changes)) {
		if (v === undefined) delete out[k as keyof T];
		else Object.defineProperty(out, k, { value: v, enumerable: true, writable: true, configurable: true });
	}
	return out;
}

/** A size in pixels, said so. */
const withPx = (p: PropDesc): PropDesc => Object.defineProperty(p, 'description', { get: () => tip('In pixels'), enumerable: true, configurable: true });

/** A component's look left to the theme (docs/editors/layout-editor/layout.md#the-themes-value): as
    the theme draws it, which the sidebar shows (./theme-values.ts); None is none at all. */
export const THEME = 'theme';

const THEMED: Choice = { value: THEME, get label() { return t('Theme'); } };

/** Theme first, at first, before the scale or the colours. */
const themed = (p: PropDesc): PropDesc => Object.defineProperty(
	keeping(p, { default: THEME, options: [THEMED, ...(p.options ?? [])] }),
	'description',
	{ get: () => tip('Theme: as the theme draws it; None: none at all'), enumerable: true, configurable: true }
);

/** A size on the spacing scale, and its Custom in pixels; `name` and `custom` say what they are. */
const space = (id: string, name: () => string, custom: () => string): PropDesc[] => [
	{ id, get name() { return name(); }, type: 'enum', default: 'none', options: SPACES, layout: true },
	withPx({ id: `custom_${id}`, get name() { return custom(); }, type: 'int', default: 8, min: 0, when: { prop: id, is: 'custom' }, layout: true })
];

const background = BACKGROUND_PROPS;

/** Background effects over the background
    (docs/editors/layout-editor/layout.md#background-effects): the window's, a stack of layers as an
    editor's background has, edited as one (`EffectsField`); a page's, a template's and a Column's,
    a Row's, a Grid's or a Stack's. */
export const EFFECTS: PropDesc = {
	id: 'effects', get name() { return t('Effects'); }, type: 'json', edit: 'effects', layout: true,
	get description() { return tip('Drawn over the background, bottom to top; a published page draws them too, still for a reader who asks for less motion'); }
};

/** The components that can have effects: those whose box is their surface and holds others. */
export const EFFECTS_ON = new Set(['column', 'row', 'grid', 'stack']);

/** Its Width or Height: as what holds it lays it out, its own size, what's free or pixels. */
const SIZES = choices(['auto', () => t('Auto')], ['hug', () => t('Hug')], ['fill', () => t('Fill')], ['fixed', () => t('Fixed')]);

const size = (id: 'width' | 'height', name: () => string, fixed: () => string, px: number): PropDesc[] => [
	{
		id, get name() { return name(); }, type: 'enum', default: 'auto', options: SIZES, layout: true,
		get description() { return tip('Auto as what holds it lays it out, Hug its own size, Fill what’s free, or Fixed in pixels'); }
	},
	withPx({ id: `fixed_${id}`, get name() { return fixed(); }, type: 'int', default: px, min: 0, when: { prop: id, is: 'fixed' }, layout: true })
];

/** In a grid, the columns and rows it spans: a hero card across the top. */
const SPANS: PropDesc[] = [
	{ id: 'span_columns', get name() { return t('Column Span'); }, type: 'int', default: 1, min: 1, within: ['grid'], get description() { return tip('The grid’s columns it takes'); }, layout: true },
	{ id: 'span_rows', get name() { return t('Row Span'); }, type: 'int', default: 1, min: 1, within: ['grid'], get description() { return tip('The grid’s rows it takes'); }, layout: true }
];

/** Frosted glass: what's behind it blurred, seen through a Background with some Opacity. */
const BACKDROP_BLUR: PropDesc = {
	id: 'backdrop_blur', get name() { return t('Backdrop Blur'); }, type: 'int', default: 0, min: 0, max: MAX_BLUR, subtype: 'pixel', layout: true,
	get description() { return tip('Blurs what’s behind it, in pixels, as frosted glass: give it a Background with less Opacity to see it'); }
};

/** Whether it stays in view as the page scrolls (docs/editors/layout-editor/layout.md#sticky):
    Sticky keeps it its Offset from the top while what holds it is on screen. */
const POSITION: PropDesc[] = [
	{
		id: 'position', get name() { return t('Position'); }, type: 'enum', default: 'normal', options: choices(['normal', () => t('Normal')], ['sticky', () => t('Sticky')]), layout: true,
		get description() { return tip('Sticky stays at the top as the page scrolls, while what holds it is on screen: a header put straight on the page stays all the way down'); }
	},
	withPx({ id: 'sticky_offset', get name() { return t('Sticky Offset'); }, type: 'int', default: 0, min: 0, when: { prop: 'position', is: 'sticky' }, layout: true })
];

/** How its surface looks: Background, Corners, Border and Shadow, each the theme's at first. */
const look = (type: string): PropDesc[] => [
	// A Button's colour is its Colour, and an Icon Button's and a Button Group's.
	...(FILLED.has(type) ? [] : [themed(background[0]), ...background.slice(1)]),
	BACKDROP_BLUR,
	themed({ id: 'radius', get name() { return t('Corners'); }, type: 'enum', default: 'none', options: RADII, layout: true }),
	withPx({ id: 'custom_radius', get name() { return t('Custom Corners'); }, type: 'int', default: 8, min: 0, when: { prop: 'radius', is: 'custom' }, layout: true }),
	themed({ id: 'border', get name() { return t('Border'); }, type: 'enum', default: 'none', options: BORDERS, layout: true }),
	{ id: 'border_colour', get name() { return t('Border Colour'); }, type: 'string', default: 'default', options: BORDER_COLOURS, edit: 'border', when: { prop: 'border', not: ['none', THEME] }, layout: true },
	themed({ id: 'shadow', get name() { return t('Shadow'); }, type: 'enum', default: 'none', options: SHADOWS, layout: true })
];

/** Whether it's shown (docs/editors/layout-editor/layout.md#visible): hidden, it takes no room, and
    bound to a control (a Switch, or a Choice being one of its options) it's shown and hidden by
    it. Edit mode still draws it, marked, to be picked. */
export const VISIBLE: PropDesc = {
	id: 'visible', get name() { return t('Visible'); }, type: 'bool', default: true, layout: true,
	get description() { return tip('Shown, or hidden and taking no room; bind it to a control for a Switch or a Choice to show and hide it'); }
};

/** Every component's Layout section, in order: Visible first; an Image keeps its own Aspect
    Ratio, a Spacer has only its spans, being only space, and a Shape no surface. Size and place
    are its box's, the rest how it looks (./layout-style.ts). */
export function layoutProps(type: string): PropDesc[] {
	if (type === 'spacer') return [VISIBLE, ...SPANS];
	// A Shape is its own fill and outline: its box has no surface to pad, colour or round.
	const surface = type !== 'shape';
	return [
		VISIBLE,
		...SPANS,
		...(COMPACT_FORM.has(type) ? [{ id: 'form', get name() { return t('Form'); }, type: 'enum', default: 'compact', options: choices(['normal', () => t('Normal')], ['compact', () => t('Compact')]), layout: true }] : []),
		...size('width', () => t('Width'), () => t('Fixed Width'), 200),
		...size('height', () => t('Height'), () => t('Fixed Height'), 120),
		{
			id: 'overflow', get name() { return t('Overflow'); }, type: 'enum', default: 'visible', options: OVERFLOWS, layout: true,
			get description() { return tip('What’s too big for its box: shown past it, scrolled, or cut off at its edge'); }
		},
		{ id: 'place', get name() { return t('Place'); }, type: 'enum', default: 'auto', options: PLACES, get description() { return tip('Where it sits in what holds it'); }, layout: true },
		...POSITION,
		...(surface ? (([pad, custom]) => [themed(pad), custom])(space('padding', () => t('Padding'), () => t('Custom Padding'))) : []),
		...space('margin', () => t('Margin'), () => t('Custom Margin')),
		...(surface ? look(type) : []),
		...(EFFECTS_ON.has(type) ? [EFFECTS] : []),
		...(type === 'image' ? [] : [
			{ id: 'aspect', get name() { return t('Aspect Ratio'); }, type: 'enum', default: 'auto', options: aspects(() => t('None')), get description() { return tip('Width to height'); }, layout: true },
			{ id: 'custom_aspect', get name() { return t('Custom Ratio'); }, type: 'string', default: '5:4', when: { prop: 'aspect', is: 'custom' }, get description() { return tip('Width to height, as 5:4, 5/4 or 1.25'); }, layout: true }
		])
	];
}

/** A widget's own: its Background and Padding, Medium at first, as a dashboard gave it. */
const OWN_SURFACE: PropDesc[] = [
	{ id: 'padding', get name() { return t('Padding'); }, type: 'enum', default: 'sm', options: SPACES },
	withPx({ id: 'custom_padding', get name() { return t('Custom Padding'); }, type: 'int', default: 8, min: 0, when: { prop: 'padding', is: 'custom' } }),
	...background.map((p) => keeping(p, { layout: undefined }))
];

/** Another type's own, a page's: a widget's, and its effects, which a dashboard has its own of. */
export const LAYOUT_SURFACE: PropDesc[] = [...OWN_SURFACE, keeping(EFFECTS, { layout: undefined })];

/** A widget's Background at first: the translucent card a dashboard and the Layout Editor draw
    it on, which None leaves out, so what's behind it shows through
    (docs/editors/dashboard/placements.md#widgets). A page has nothing to be a card on. */
export const CARD = 'card';

/** A widget's own, as a layout's but for its Background's Card. */
export const WIDGET_SURFACE: PropDesc[] = OWN_SURFACE.map((p) =>
	p.id !== 'background' ? p : Object.defineProperty(
		keeping(p, { default: CARD, options: [{ value: CARD, get label() { return t('Card'); } }, ...BACKGROUNDS] }),
		'description',
		{ get: () => tip('Card, the translucent card it’s drawn on, or None, nothing behind it, so what’s behind it shows through; or a colour or picture of its own'), enumerable: true, configurable: true }
	)
);

/** What a layout's own surface takes: a widget's, or another type's. */
export const surfaceOf = (widget: boolean): PropDesc[] => (widget ? WIDGET_SURFACE : LAYOUT_SURFACE);

/** What holds a component lays it out as: a column, a row, a grid or a stack of layers. */
export type Within = 'col' | 'row' | 'grid' | 'stack';

/** By its container's type; the widget's own column, a Card's and a tab's are columns. */
export const withinOf = (type: string | undefined): Within =>
	type === 'row' ? 'row' : type === 'grid' ? 'grid' : type === 'stack' ? 'stack' : 'col';

/** A property shown only while another is set so (`when`), or bound to come from elsewhere, and
    one for where it is only there (`within`). */
export function shows(p: PropDesc, bound: Record<string, Binding>, all: PropDesc[], within: Within = 'col'): boolean {
	if (p.within && !p.within.includes(within)) return false;
	if (!p.when) return true;
	const b = bound[p.when.prop];
	if (b && b.kind !== 'static') return true;
	const v = b?.value ?? all.find((x) => x.id === p.when?.prop)?.default;
	if (p.when.not === undefined) return v === p.when.is;
	return Array.isArray(p.when.not) ? !p.when.not.includes(String(v)) : v !== p.when.not;
}

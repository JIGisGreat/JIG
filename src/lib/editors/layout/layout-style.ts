/* A component's Layout as CSS (docs/editors/layout-editor/layout.md), on the design system's
   tokens: its box (where it sits, its size and shape) on the component's own element, and how
   it looks (Padding, Background, Corners, Border, Shadow) on its surface, its design-system
   component's when it draws one (`surface`), over the theme's look as CSS has it. The box is the
   component: what it draws fills it. */

import { asLayers, type EffectLayer } from '#lib/app/effect-layers.ts';
import { MAX_BLUR, blurVar, dimLayer, within } from '#lib/app/picture-look.ts';
import { FILLED } from './action-controls.ts';
import { fit, isFixed, type FixedPicture, type Get } from './background.ts';
import { ASPECT, backgroundColour, borderColour, CARD, EFFECTS_ON, ratioOf, THEME, type Within } from './layout.ts';
import { pictureUrl } from './values.ts';
import { printing } from '#lib/components/web-pictures.svelte.ts';

const str = (get: Get, id: string) => String(get(id) ?? '');

/** Its picture from the files folder or the image resources, as a URL; '' for none. One from the
    web isn't shown: it would load without being asked, which a widget's pictures never do. Rendered,
    it's named in Render Layout's answer with the rest left out (`printing`). */
function source(get: Get): string {
	const src = str(get, 'background_picture').trim();
	if (/^https?:\/\//i.test(src) && printing.on) printing.skipped.add(src);
	return !src || /^https?:\/\//i.test(src) ? '' : pictureUrl(src).replace(/["\\\n]/g, '');
}


/** A background picture as CSS: its Dim a layer over it, its Blur a custom property
    (docs/editors/layout-editor/components/pictures.md#pictures), and Fixed CSS's own, unless `still` keeps
    it out: a page that flows draws a Fixed one as a layer (`fixedPicture`), a sized one never. */
export function pictureStyle(get: Get, still = false): string[] {
	const url = source(get);
	if (!url) return [];
	const f = fit(get);
	const fixed = !still && isFixed(get) ? ' fixed' : '';
	const dim = dimLayer(Number(get('background_dim')) || 0);
	const blur = blurVar(Number(get('background_blur')) || 0);
	return [`background: ${dim ? `${dim}, ` : ''}url("${url}") ${f.at} / ${f.size} ${f.repeat}${fixed}`, ...(blur ? [blur] : [])];
}

/** A flowing page's picture when it's Fixed; null otherwise. */
export function fixedPicture(get: Get): FixedPicture | null {
	const url = isFixed(get) ? source(get) : '';
	if (!url) return null;
	const f = fit(get);
	return { url, dim: Number(get('background_dim')) || 0, blur: Number(get('background_blur')) || 0, fit: `background-size: ${f.size}; background-position: ${f.at}; background-repeat: ${f.repeat}` };
}

/** A size on a scale as CSS: the token, Custom's pixels, or 0 for None; '' for the theme's
    (`THEME`) or one it doesn't know. */
export function scaled(get: Get, id: string, scale: 'space' | 'radius'): string {
	const v = str(get, id);
	if (v === 'custom') return `${Math.max(0, Number(get(`custom_${id}`)) || 0)}px`;
	if (v === 'none') return '0';
	if (scale === 'radius' && v === 'pill') return 'var(--radius-pill)';
	return v && v !== THEME && /^[0-9a-z]+$/.test(v) ? `var(--${scale}-${v})` : '';
}

/** A page's background effects (docs/editors/layout-editor/layout.md#background-effects): its own,
    once it sets any, else those of the innermost of the Web Templates around it (`under`,
    innermost first) that sets any. */
export function pageEffects(own: Surfaced | undefined, ...under: (Surfaced | undefined)[]): EffectLayer[] {
	const set = [own, ...under].find((x) => x?.def?.surface?.effects);
	return set ? asLayers(set.surface('effects')) : [];
}

/** A Column's, a Row's, a Grid's or a Stack's background effects; none for another. */
export const effectsOf = (type: string, get: Get): EffectLayer[] => (EFFECTS_ON.has(type) ? asLayers(get('effects')) : []);

/** What has a surface of its own: a layout's instance. */
interface Surfaced {
	def?: { surface?: Record<string, unknown> } | null;
	surface: (id: string) => unknown;
}

/** The widget's own style, on its column; without its Padding where that goes on what a Page
    fills its template's slots with instead (`padStyle`). A page `at` its size (or printed) never
    fixes its picture in the window; one that `flows` draws a Fixed picture as a layer
    (`pagePicture`), the page's own colour under it. */
export function widgetStyle(get: Get, pad = true, at: 'widget' | 'sized' | 'flows' = 'widget'): string {
	const css = pad ? [padStyle(get)] : [];
	const bg = str(get, 'background');
	if (bg === 'picture' && at === 'flows' && fixedPicture(get)) css.push('background: var(--colour-bg-base)');
	else if (bg === 'picture') {
		const p = pictureStyle(get, at === 'sized');
		css.push(...(p.length ? p : ['background: none']));
	}
	// Card and None draw nothing of their own: what shows it draws the card, or leaves it out.
	else if (bg !== 'none' && bg !== CARD) css.push(`background: ${backgroundColour(bg, get('background_opacity'))}`);
	return css.join('; ');
}

/** A flowing page's Fixed picture (docs/editors/layout-editor/layout.md#background), drawn as a
    layer kept in the reader's window: its own, or else that of the innermost of the Web Templates
    around it (`under`, innermost first) whose Background is set, when that's a Fixed picture. */
export function pagePicture(own: Surfaced | undefined, ...under: (Surfaced | undefined)[]): FixedPicture | null {
	const set = [own, ...under].find((x) => x?.def && !['none', CARD, ''].includes(String(x.surface('background') ?? '')));
	if (!set) return null;
	const get = (id: string) => set.surface(id);
	return isFixed(get) ? fixedPicture(get) : null;
}

/** A flowing page's style over its Web Template's: the template's blur doesn't carry to a
    picture of the page's own, which takes its own Dim and Blur (none, where it sets none). */
export function overTemplate(under: string, own: string): string {
	return `${/(^|[;\s])background:/.test(own) ? under.replace(/--picture-blur:\s*[\d.]+px;?/g, '') : under} ${own}`;
}

/** Its Padding alone: a Page's, on what it fills its template's slots with, so its own
    components sit in from the edge as they do drawn alone
    (docs/library/sites/building-a-site.md#slots). */
export const padStyle = (get: Get): string => `padding: ${scaled(get, 'padding', 'space') || '0'}`;

/** The components whose Width, left at Auto, is their own (Hug) wherever they are: those of a
    size set in pixels, or of a few words. */
const HUGS = new Set(['button', 'iconbutton', 'buttongroup', 'splitbutton', 'badge', 'icon', 'avatar', 'avatargroup', 'spinner', 'progressring', 'stars', 'qrcode']);

/** Its Width left at Auto: those in `HUGS` their own; an Image's, its picture's when it
    has a Max Size, and otherwise what holds it, as its Max Size of 0 says. */
function autoWidth(get: Get, type: string): string {
	if (HUGS.has(type)) return 'hug';
	if (type === 'image') return Number(get('max')) > 0 ? 'hug' : 'fill';
	return 'auto';
}

/** The components that draw a surface of their own, which their look goes on (`surface`): a
    Choice only as Segments, Radio Buttons having none. Every other's box is its surface. */
const SURFACED = new Set([
	'card', 'stat', 'badge', 'button', 'iconbutton', 'buttongroup', 'alert', 'callout', 'textfield', 'textarea', 'password', 'code', 'phone', 'number',
	'counter', 'select', 'multiselect', 'tags', 'date', 'time'
]);

export const hasSurface = (type: string, get: Get): boolean => SURFACED.has(type) || (type === 'choice' && str(get, 'style') === 'segments');

/** Marks a design-system component's surface in the Layout Editor's canvas, for its sidebar to
    read the theme's look there (./theme-values.ts). */
export const SURFACE_MARK = '--wn-surface: 1';

/** What a component's design-system component draws on its surface, if it draws one, `marked`
    with `SURFACE_MARK`. */
export function surfaceOn(get: Get, type: string, marked: boolean): string | undefined {
	if (type === 'spacer' || !hasSurface(type, get)) return undefined;
	const css = surfaceStyle(get, type);
	return marked ? `${SURFACE_MARK}; ${css}` : css || undefined;
}

/** How it looks: Padding, Background, Corners, Border and Shadow, each over the theme's look
    unless it's the theme's (`THEME`), None taking the theme's away; a Button's colour is its
    Colour, so it has no Background, nor has a button of the others coloured so. */
export function surfaceStyle(get: Get, type: string): string {
	const css: string[] = [];
	const pad = scaled(get, 'padding', 'space');
	if (pad) css.push(`padding: ${pad}`);
	const bg = FILLED.has(type) ? THEME : str(get, 'background');
	if (bg === 'picture') css.push(...pictureStyle(get));
	else if (bg === 'none') css.push('background: none');
	else if (bg && bg !== THEME) css.push(`background: ${backgroundColour(bg, get('background_opacity'))}`);
	// Frosted glass: what's behind it blurred, through what of its Background lets it show.
	const frost = within(Number(get('backdrop_blur')) || 0, MAX_BLUR) ?? 0;
	if (frost) css.push(`backdrop-filter: blur(${frost}px)`, `-webkit-backdrop-filter: blur(${frost}px)`);
	const radius = scaled(get, 'radius', 'radius');
	if (radius) css.push(`border-radius: ${radius}`);
	const border = str(get, 'border');
	if (border === 'none') css.push('border: none');
	else if (border && border !== THEME && /^[a-z]+$/.test(border)) css.push(`border: var(--border-width-${border}) solid ${borderColour(str(get, 'border_colour'))}`);
	const shadow = str(get, 'shadow');
	if (shadow === 'none') css.push('box-shadow: none');
	else if (shadow && shadow !== THEME && /^[0-9a-z]+$/.test(shadow)) css.push(`box-shadow: var(--shadow-${shadow})`);
	return css.join('; ');
}

type Align = 'start' | 'middle' | 'end';

/** A place as where it sits across (h) and down (v); a widget saved before version 3 may still
    have a Stretch bound to come from elsewhere, which places it nowhere. */
function axes(place: string): { h: Align; v: Align } | null {
	const [a, b] = place.split('-');
	const v: Align | null = a === 'top' ? 'start' : a === 'bottom' ? 'end' : a === 'center' || a === 'left' || a === 'right' ? 'middle' : null;
	if (!v) return null;
	const side = b ?? (a === 'left' || a === 'right' ? a : '');
	const h: Align = side === 'left' ? 'start' : side === 'right' ? 'end' : 'middle';
	return { h, v };
}

/** As CSS's alignments. */
const SELF: Record<Align, string> = { start: 'flex-start', middle: 'center', end: 'flex-end' };
const GRID: Record<Align, string> = { start: 'start', middle: 'center', end: 'end' };

/** Along a flex container's line, a place is the free space taken before it, or around it; at
    the start it's where it would be anyway. */
function along(a: Align, row: boolean): string[] {
	const [before, after] = row ? ['margin-left', 'margin-right'] : ['margin-top', 'margin-bottom'];
	const out: string[] = [];
	if (a !== 'start') out.push(`${before}: auto`);
	if (a === 'middle') out.push(`${after}: auto`);
	return out;
}

function placed(place: string, within: Within): string[] {
	const at = axes(place);
	if (!at) return [];
	if (within === 'grid' || within === 'stack') return [`justify-self: ${GRID[at.h]}`, `align-self: ${GRID[at.v]}`];
	const row = within === 'row';
	return [`align-self: ${SELF[row ? at.v : at.h]}`, ...along(row ? at.h : at.v, row)];
}

/** Its Width and Height: Hug (its own size, no more than what holds it), Fill (along a row or
    column, a share of its free space, along a column no less than what's in it; across, all of it) or Fixed pixels; Auto is as what holds
    it lays it out (a column's Align, a row's Justify), unless `autoWidth` says otherwise. */
function sized(get: Get, type: string, within: Within): string[] {
	const width = str(get, 'width') === 'auto' ? autoWidth(get, type) : str(get, 'width');
	const flex = within === 'row' || within === 'col';
	const out: string[] = [];
	for (const [v, prop, fixed, main] of [
		[width, 'width', 'fixed_width', within === 'row'],
		[str(get, 'height'), 'height', 'fixed_height', within === 'col']
	] as const) {
		const px = `${Math.max(0, Number(get(fixed)) || 0)}px`;
		if (flex && main) {
			if (v === 'hug') out.push('flex: 0 1 auto');
			// Along a row it may be narrower than what's in it, which wraps; along a column no
			// shorter, so a column of no height of its own (a page that flows, a widget fitted to
			// it) grows with it rather than to nothing. A box that scrolls or cuts off may be.
			else if (v === 'fill') out.push('flex: 1 1 0', ...(prop === 'width' ? ['min-width: 0'] : []));
			else if (v === 'fixed') out.push(`flex: 0 0 ${px}`);
		} else if (v === 'hug') out.push(`${prop}: fit-content`, `max-${prop}: 100%`);
		else if (v === 'fixed') out.push(`${prop}: ${px}`, `max-${prop}: 100%`);
		else if (v === 'fill') out.push(`${flex ? 'align' : prop === 'width' ? 'justify' : 'align'}-self: stretch`, `${prop}: auto`);
	}
	return out;
}

/** The columns and rows it spans in a grid of so many columns, no more than it has, and of its
    columns on a phone (`--wn-narrow-span`, set on each, as a grid inside inherits it otherwise). */
function spans(get: Get, within: Within, columns: number, narrow = columns): string[] {
	if (within !== 'grid') return [];
	const n = (id: string, most: number) => Math.max(1, Math.min(most, Math.floor(Number(get(id)) || 1)));
	const [c, r] = [n('span_columns', columns), n('span_rows', 12)];
	return [...(c > 1 ? [`grid-column: span ${c}`] : []), ...(r > 1 ? [`grid-row: span ${r}`] : []), `--wn-narrow-span: ${Math.min(c, narrow)}`];
}

/** A grid's columns, and its columns on a phone, no more than it has
 * (docs/editors/layout-editor/layout.md#a-grid-on-a-phone). */
export function gridColumns(get: Get): { columns: number; narrow: number } {
	const columns = Math.max(1, Math.min(12, Number(get('columns')) || 1));
	const phone = Math.floor(Number(get('phone_columns')));
	return { columns, narrow: Math.max(1, Math.min(columns, Number.isFinite(phone) ? phone : 1)) };
}

/** A grid's columns, and its rows' height: Fit, Equal (each the tallest's) or Custom pixels; on a
    page narrower than 600 pixels, a phone's, WidgetNode's rule takes its columns on a phone. */
export function gridStyle(get: Get): string {
	const { columns, narrow } = gridColumns(get);
	const rows = str(get, 'row_height');
	const auto = rows === 'equal' ? 'minmax(0, 1fr)' : rows === 'custom' ? `${Math.max(0, Number(get('custom_row_height')) || 0)}px` : 'auto';
	return `gap: ${scaled(get, 'gap', 'space') || '0'}; grid-template-columns: repeat(${columns}, minmax(0, 1fr)); grid-auto-rows: ${auto}; --wn-narrow-columns: ${narrow}`;
}

/** Row and Column's Justify, as CSS's; Fill grows what's inside, left at Auto, to share the free
    space. */
export const JUSTIFY: Record<string, string> = {
	fill: 'flex-start', start: 'flex-start', 'center': 'center', end: 'flex-end', between: 'space-between', around: 'space-around', evenly: 'space-evenly'
};

/** A Spacer: the free space along its row or column (Fill), or a size on the spacing scale. */
export function spacerStyle(get: Get, within: Within, columns: number, narrow = columns): string {
	const css = spans(get, within, columns, narrow);
	const size = str(get, 'size') === 'fill' ? '' : scaled(get, 'size', 'space') || '0';
	if (within === 'row' || within === 'col') css.push(size ? `flex: 0 0 ${size}` : 'flex: 1 1 0');
	else if (size) css.push(`min-height: ${size}`);
	return css.join('; ');
}

/** Its Position's Sticky (docs/editors/layout-editor/layout.md#sticky): kept its Offset from the
    top of what scrolls while what holds it is on screen, over what comes after it. */
export function sticky(get: Get): string[] {
	if (str(get, 'position') !== 'sticky') return [];
	const top = Math.max(0, Math.min(10000, Math.round(Number(get('sticky_offset')) || 0)));
	return ['position: sticky', `top: ${top}px`, 'z-index: var(--z-raised)'];
}

/** A component's box as an inline style, in a grid of so many columns: its spans, Margin, Aspect
    Ratio, Place and size, and how it looks too unless it has a surface of its own. */
export function boxStyle(get: Get, type: string, within: Within, columns = 12, narrow = columns): string {
	const css: string[] = spans(get, within, columns, narrow);
	// None is no margin, as the box has none of its own.
	const margin = scaled(get, 'margin', 'space');
	if (margin && margin !== '0') css.push(`margin: ${margin}`);
	const aspect = str(get, 'aspect');
	if (aspect && aspect !== 'auto') {
		const r = ratioOf(aspect, str(get, 'custom_aspect'));
		if (r) css.push(`aspect-ratio: ${ASPECT[aspect] ? `var(--aspect-ratio--${aspect})` : r}`);
	}
	css.push(...placed(str(get, 'place'), within), ...sized(get, type, within), ...sticky(get));
	// Scrolled or cut off within its box; printed, where nothing scrolls, Scroll cuts off too.
	const overflow = str(get, 'overflow');
	if (overflow === 'scroll') css.push('overflow: auto');
	else if (overflow === 'hidden') css.push('overflow: hidden');
	if (!hasSurface(type, get)) css.push(surfaceStyle(get, type));
	return css.filter(Boolean).join('; ');
}

/** An Image's picture, which its box hugs while it has a Max Size: that caps its longer side, an
    Aspect Ratio, or else the picture's own (`natural`, once it's loaded), shaping it, the picture
    filling it as Fit says; with none it fills the box. */
export function imageFrame(p: (id: string) => unknown, natural: number): string {
	const str = (id: string) => String(p(id) ?? '');
	const ratio = ratioOf(str('ratio'), str('custom_ratio'));
	const max = Math.max(0, Number(p('max')) || 0);
	const css = [`object-fit: ${str('fit')}`];
	if (ratio) css.push(`aspect-ratio: ${ratio}`, 'height: auto');
	const shape = ratio || natural;
	if (!max) css.push('width: 100%');
	else if (shape) css.push(`width: ${Math.round(max * Math.min(1, shape))}px`, 'max-width: 100%');
	else css.push(`max-width: min(100%, ${max}px)`, `max-height: ${max}px`);
	return css.join('; ');
}

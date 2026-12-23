/* A Background (docs/editors/layout-editor/layout.md#background), one shape wherever it's set: a
   component's or a container's (./layout.ts' Layout section), a widget's and a page's or a
   template's own (`OWN_SURFACE`). It's one of the theme's surfaces or tints, the user's own colour,
   either at an Opacity, or a picture with its Dim, Blur, Size, Position, Repeat and Attachment.
   Drawn as CSS by ./layout-style.ts, and a page's Fixed picture as a layer kept in the reader's
   window (./SurfaceEffects.svelte), so a published page carries it all with no script. Kept free
   of the app's modules (./layout.ts builds on it, and ./values.ts leads back to it). */

import { MAX_BLUR, MAX_DIM } from '#lib/app/picture-look.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { isHex } from '#lib/utils/css_colour.ts';
import type { Choice, PropDesc } from './components.ts';

const choices = (...pairs: [string, () => string][]): Choice[] => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

/** A background: one of the theme's surfaces or tints, a picture, or the user's own colour. */
export const BACKGROUNDS = choices(
	['none', () => t('None')], ['surface', () => t('Surface')], ['raised', () => t('Raised')], ['subtle', () => t('Subtle')], ['base', () => t('Page')],
	['primary', () => t('Primary')], ['accent', () => t('Accent')], ['success', () => t('Success')], ['info', () => t('Info')], ['warning', () => t('Warning')], ['error', () => t('Error')],
	['picture', () => t('Picture')]
);

const BACKGROUND: Record<string, string> = {
	// A widget's Card, as `.board-card` draws it (styles/components/window.css): its swatch.
	card: 'color-mix(in srgb, var(--colour-bg-surface) 88%, transparent)',
	surface: 'var(--colour-bg-surface)',
	raised: 'var(--colour-bg-surface-raised)',
	subtle: 'var(--colour-bg-subtle)',
	base: 'var(--colour-bg-base)',
	primary: 'var(--colour-primary-subtle)',
	accent: 'var(--colour-accent-subtle)',
	success: 'var(--colour-feedback-success-subtle)',
	info: 'var(--colour-feedback-info-subtle)',
	warning: 'var(--colour-feedback-warning-subtle)',
	error: 'var(--colour-feedback-error-subtle)'
};

/** A percentage kept in 0 to 100; 100 for what isn't a number. */
const percent = (v: unknown): number => {
	const n = Number(v ?? 100);
	return Number.isFinite(n) ? Math.round(Math.min(100, Math.max(0, n))) : 100;
};

/** A background colour as CSS, at an Opacity in percent (all of it at first); transparent for
    none, a picture or one it doesn't know. The user's own keeps its own alpha too. */
export function backgroundColour(v: string, opacity: unknown = 100): string {
	const colour = isHex(v) ? v.trim() : BACKGROUND[v];
	if (!colour) return 'transparent';
	const o = percent(opacity);
	return o < 100 ? `color-mix(in srgb, ${colour} ${o}%, transparent)` : colour;
}

/** The values a Background has that aren't a colour: none, the theme's (`THEME` in ./layout.ts), a
    widget's Card and a picture. */
const NOT_COLOURS = ['none', 'theme', 'card', 'picture'];

const PICTURE = { prop: 'background', is: 'picture' };

/** Where a picture sits in its box: one of nine points. */
const POSITIONS = choices(
	['top-left', () => t('Top Left')], ['top', () => t('Top')], ['top-right', () => t('Top Right')],
	['left', () => t('Left')], ['center', () => t('Centre')], ['right', () => t('Right')],
	['bottom-left', () => t('Bottom Left')], ['bottom', () => t('Bottom')], ['bottom-right', () => t('Bottom Right')]
);

/** Its Background and what goes with it, in the order the sidebar shows them. */
export const BACKGROUND_PROPS: PropDesc[] = [
	{ id: 'background', get name() { return t('Background'); }, type: 'string', default: 'none', options: BACKGROUNDS, edit: 'background', layout: true },
	{
		id: 'background_opacity', get name() { return t('Background Opacity'); }, type: 'int', default: 100, min: 0, max: 100, subtype: 'percentage', when: { prop: 'background', not: NOT_COLOURS },
		get description() { return tip('How much of its colour shows, in percent: less lets what’s behind it through'); }, layout: true
	},
	{
		id: 'background_picture', get name() { return t('Picture'); }, type: 'string', default: '', subtype: 'file_path', picture: 'shown', when: PICTURE,
		get description() { return tip('A picture in the files folder or the image resources'); }, layout: true
	},
	{
		id: 'background_dim', get name() { return t('Dim'); }, type: 'int', default: 0, min: 0, max: MAX_DIM, subtype: 'percentage', when: PICTURE,
		get description() { return tip('How far the picture fades into the page’s colour, in percent, so what’s over it reads'); }, layout: true
	},
	{
		id: 'background_blur', get name() { return t('Blur'); }, type: 'int', default: 0, min: 0, max: MAX_BLUR, subtype: 'pixel', when: PICTURE,
		get description() { return tip('How much the picture is blurred, in pixels, within its edges'); }, layout: true
	},
	{
		id: 'background_size', get name() { return t('Picture Size'); }, type: 'enum', default: 'cover', when: PICTURE, layout: true,
		options: choices(['cover', () => t('Cover')], ['contain', () => t('Contain')], ['auto', () => t('Auto')], ['custom', () => t('Custom')]),
		get description() { return tip('Cover fills it, cut to fit; Contain shows all of the picture; Auto at its own size; Custom at a width in pixels'); }
	},
	{
		id: 'background_custom_size', get name() { return t('Picture Width'); }, type: 'int', default: 320, min: 1, when: { prop: 'background_size', is: 'custom' }, layout: true,
		get description() { return tip('In pixels, its height in proportion'); }
	},
	{
		id: 'background_position', get name() { return t('Picture Position'); }, type: 'enum', default: 'center', options: POSITIONS, when: PICTURE, layout: true,
		get description() { return tip('Where the picture sits, and what’s kept when it’s cut to fit'); }
	},
	{
		id: 'background_repeat', get name() { return t('Repeat'); }, type: 'enum', default: 'none', when: PICTURE, layout: true,
		options: choices(['none', () => t('None')], ['both', () => t('Both Ways')], ['x', () => t('Across')], ['y', () => t('Down')]),
		get description() { return tip('Tiled across, down or both, where the picture is smaller than its box'); }
	},
	{
		id: 'background_attachment', get name() { return t('Attachment'); }, type: 'enum', default: 'scroll', when: PICTURE, layout: true,
		options: choices(['scroll', () => t('Scrolls with the Page')], ['fixed', () => t('Fixed')]),
		get description() { return tip('Fixed keeps it still in the window as the page scrolls, sized to the window, so it’s the same on a short page and a long one'); }
	}
];

/** As CSS's: one keyword is the middle of the other side. */
const AT: Record<string, string> = {
	'top-left': 'left top', top: 'top', 'top-right': 'right top', left: 'left', 'center': 'center', right: 'right',
	'bottom-left': 'left bottom', bottom: 'bottom', 'bottom-right': 'right bottom'
};
const REPEAT: Record<string, string> = { none: 'no-repeat', both: 'repeat', x: 'repeat-x', y: 'repeat-y' };

export type Get = (id: string) => unknown;

const str = (get: Get, id: string) => String(get(id) ?? '');

/** A picture's Size, Position and Repeat as CSS's values. */
export function fit(get: Get): { size: string; at: string; repeat: string } {
	const size = str(get, 'background_size');
	const px = Math.max(1, Math.min(10000, Math.round(Number(get('background_custom_size')) || 320)));
	return {
		size: size === 'contain' || size === 'auto' ? size : size === 'custom' ? `${px}px auto` : 'cover',
		// physical: a picture's place is the screen's, as a Place's points are.
		at: AT[str(get, 'background_position')] ?? 'center',
		repeat: REPEAT[str(get, 'background_repeat')] ?? REPEAT.none
	};
}

/** Whether its picture is Fixed in the window. */
export const isFixed = (get: Get): boolean => str(get, 'background') === 'picture' && str(get, 'background_attachment') === 'fixed';

/** A page's Fixed picture, drawn as a layer the window's size, kept in it as the page scrolls. */
export interface FixedPicture {
	url: string;
	dim: number;
	blur: number;
	/** Its Size, Position and Repeat, as an inline style. */
	fit: string;
}

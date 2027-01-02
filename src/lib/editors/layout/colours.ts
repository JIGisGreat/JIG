/* The colours a widget's components take (docs/editors/layout-editor/layout-document.md): one of
   the theme's, by name, or the user's own (`#rrggbb`), as a property's value. Text and icons take
   a text colour; a button a fill, with the text on it chosen to read. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { luminance } from '#lib/utils/contrast.ts';
import { isHex } from '#lib/utils/css_colour.ts';
import type { Choice } from './components.ts';

const choices = (...pairs: [string, () => string][]): Choice[] => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

/** A Text's or an Icon's: the theme's text colours, then its feedback ones. */
export const TEXT_COLOURS = choices(
	['primary', () => t('Normal')], ['secondary', () => t('Quiet')], ['tertiary', () => t('Faint')], ['accent', () => t('Accent')],
	['success', () => t('Success')], ['warning', () => t('Warning')], ['error', () => t('Error')]
);

/** A Button's: Normal is its style's own (the theme's primary for Solid). */
export const FILL_COLOURS = choices(['primary', () => t('Normal')], ['accent', () => t('Accent')], ['success', () => t('Success')], ['warning', () => t('Warning')], ['error', () => t('Error')]);

const TEXT: Record<string, string> = {
	primary: 'var(--colour-text-primary)',
	secondary: 'var(--colour-text-secondary)',
	tertiary: 'var(--colour-text-tertiary)',
	accent: 'var(--colour-accent)',
	success: 'var(--colour-feedback-success-text)',
	warning: 'var(--colour-feedback-warning-text, var(--colour-feedback-warning))',
	error: 'var(--colour-feedback-error-text)'
};

/** The fill and the text on it, as the design system's Danger button pairs them. */
const FILL: Record<string, [string, string]> = {
	primary: ['var(--colour-primary)', 'var(--colour-text-on-primary)'],
	accent: ['var(--colour-accent)', 'var(--colour-accent-subtle)'],
	success: ['var(--colour-feedback-success)', 'var(--colour-feedback-success-subtle)'],
	warning: ['var(--colour-feedback-warning)', 'var(--colour-feedback-warning-subtle)'],
	error: ['var(--colour-feedback-error)', 'var(--colour-feedback-error-subtle)']
};

/** The user's own colour: `#rgb`, `#rrggbb` or with alpha. */
export const isOwn = isHex;

/** As CSS, for text or an icon; the theme's text colour for a value it doesn't know. */
export function textColour(v: string, fallback = 'primary'): string {
	return isOwn(v) ? v.trim() : (TEXT[v] ?? TEXT[fallback]);
}

/** As CSS, a fill and the text on it; the theme's primary for a value it doesn't know. */
export function fillColour(v: string): { fill: string; on: string } {
	if (isOwn(v)) return { fill: v.trim(), on: light(v.trim()) ? '#000000' : '#ffffff' };
	const [fill, on] = FILL[v] ?? FILL.primary;
	return { fill, on };
}

/** Whether black reads better on it than white. */
function light(hex: string): boolean {
	return luminance(hex) > 0.179;
}

/** A Shape's fill, line or outline (docs/editors/layout-editor/components/display.md#shapes): none, the
    theme's strong colours, its text's and its surfaces'. */
export const SHAPE_COLOURS = choices(
	['none', () => t('None')], ['primary', () => t('Primary')], ['accent', () => t('Accent')], ['success', () => t('Success')], ['info', () => t('Info')],
	['warning', () => t('Warning')], ['error', () => t('Error')], ['text', () => t('Normal')], ['quiet', () => t('Quiet')], ['border', () => t('Border')],
	['surface', () => t('Surface')], ['subtle', () => t('Subtle')], ['page', () => t('Page')]
);

const SHAPE: Record<string, string> = {
	primary: 'var(--colour-primary)',
	accent: 'var(--colour-accent)',
	success: 'var(--colour-feedback-success)',
	info: 'var(--colour-feedback-info)',
	warning: 'var(--colour-feedback-warning)',
	error: 'var(--colour-feedback-error)',
	text: 'var(--colour-text-primary)',
	quiet: 'var(--colour-text-secondary)',
	border: 'var(--colour-border-strong)',
	surface: 'var(--colour-bg-surface)',
	subtle: 'var(--colour-bg-subtle)',
	page: 'var(--colour-bg-base)'
};

/** As CSS; '' for none, or one it doesn't know. */
export function shapeColour(v: string): string {
	return isOwn(v) ? v.trim() : (SHAPE[v] ?? '');
}

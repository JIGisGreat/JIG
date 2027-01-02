/* A Text component's type (docs/editors/layout-editor/components/text.md#text-and-headings): its Size on the type
   scale or in pixels, its Weight, Font, Line Height and Letter Spacing from the design system's
   tokens, its styles, Transform, Align and Vertical Align. Drawn as one inline style. */

import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { Choice, PropDesc } from './components.ts';
import { keeping, THEME } from './layout.ts';

const choices = (...pairs: [string, () => string][]): Choice[] => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

const SIZES = ['2xs', 'xs', 'sm', 'md', 'lg', 'xl', '2xl', '3xl', '4xl', '5xl'];
const WEIGHTS = ['light', 'regular', 'medium', 'semibold', 'bold', 'black'];
const FONTS = ['body', 'display', 'mono', 'quote'];
const LEADING = ['none', 'tight', 'snug', 'normal', 'relaxed', 'loose'];
const TRACKING = ['tightest', 'tight', 'normal', 'wide', 'wider', 'widest'];
const TRANSFORMS = ['none', 'uppercase', 'lowercase', 'capitalize'];
const ALIGNS = ['left', 'center', 'right', 'justify'];

export const TEXT_PROPS: PropDesc[] = [
	{ id: 'size', get name() { return t('Size'); }, type: 'enum', default: 'sm', options: [...SIZES.map((s) => ({ value: s, label: s.toUpperCase() })), { value: 'custom', get label() { return t('Custom'); } }] },
	{ id: 'custom_size', get name() { return t('Custom Size'); }, type: 'int', default: 72, min: 1, when: { prop: 'size', is: 'custom' }, get description() { return tip('In pixels: a slide’s title or a poster’s'); } },
	{ id: 'weight', get name() { return t('Weight'); }, type: 'enum', default: 'regular', options: choices(['light', () => t('Light')], ['regular', () => t('Regular')], ['medium', () => t('Medium')], ['semibold', () => t('Semibold')], ['bold', () => t('Bold')], ['black', () => t('Black')]) },
	{ id: 'font', get name() { return t('Font'); }, type: 'enum', default: 'body', options: choices(['body', () => t('Body')], ['display', () => t('Display')], ['mono', () => t('Mono')], ['quote', () => t('Quote')]) },
	{ id: 'italic', get name() { return t('Italic'); }, type: 'bool', default: false },
	{ id: 'underline', get name() { return t('Underline'); }, type: 'bool', default: false },
	{ id: 'strikethrough', get name() { return t('Strikethrough'); }, type: 'bool', default: false },
	{ id: 'transform', get name() { return t('Transform'); }, type: 'enum', default: 'none', options: choices(['none', () => t('None')], ['uppercase', () => t('Uppercase')], ['lowercase', () => t('Lowercase')], ['capitalize', () => t('Capitalize')]) },
	{ id: 'line_height', get name() { return t('Line Height'); }, type: 'enum', default: 'normal', options: choices(['none', () => t('None')], ['tight', () => t('Tight')], ['snug', () => t('Snug')], ['normal', () => t('Normal')], ['relaxed', () => t('Relaxed')], ['loose', () => t('Loose')]) },
	{ id: 'letter_spacing', get name() { return t('Letter Spacing'); }, type: 'enum', default: 'normal', options: choices(['tightest', () => t('Tightest')], ['tight', () => t('Tight')], ['normal', () => t('Normal')], ['wide', () => t('Wide')], ['wider', () => t('Wider')], ['widest', () => t('Widest')]) }
];

export const ALIGN_CHOICES = choices(['left', () => t('Left')], ['center', () => t('Centre')], ['right', () => t('Right')], ['justify', () => t('Justify')]);

/** Where the text sits in a box taller than it, as a page's text boxes are. */
export const VERTICAL_ALIGN: PropDesc = {
	id: 'vertical_align', get name() { return t('Vertical Align'); }, type: 'enum', default: 'top',
	options: choices(['top', () => t('Top')], ['middle', () => t('Middle')], ['bottom', () => t('Bottom')]),
	get description() { return tip('Where it sits in a box taller than it'); }
};

const DOWN: Record<string, string> = { middle: 'center', bottom: 'flex-end' };

/** A value from its list, or the property's default: a bound one can be anything. */
const one = (list: string[], v: unknown, or: string) => (list.includes(String(v)) ? String(v) : or);

/** A Text's style, from its properties (`get`); its Colour is drawn with it. A Heading's and a
    Markdown's leave out each left to the theme, which their own elements draw. */
export function textStyle(get: (id: string) => unknown): string {
	const own = (id: string) => get(id) !== THEME;
	const lines = [get('underline') === true && 'underline', get('strikethrough') === true && 'line-through'].filter(Boolean);
	const custom = get('size') === 'custom' ? Math.max(1, Math.min(1000, Number(get('custom_size')) || 0)) : 0;
	const down = DOWN[String(get('vertical_align'))];
	return [
		own('size') && (custom ? `font-size: ${custom}px` : `font-size: var(--font-size-${one(SIZES, get('size'), 'sm')})`),
		own('weight') && `font-weight: var(--font-weight-${one(WEIGHTS, get('weight'), 'regular')})`,
		own('font') && `font-family: var(--font-family-${one(FONTS, get('font'), 'body')})`,
		own('line_height') && `line-height: var(--font-leading-${one(LEADING, get('line_height'), 'normal')})`,
		own('letter_spacing') && `letter-spacing: var(--font-tracking-${one(TRACKING, get('letter_spacing'), 'normal')})`,
		own('transform') && `text-transform: ${one(TRANSFORMS, get('transform'), 'none')}`,
		own('align') && `text-align: ${one(ALIGNS, get('align'), 'left')}`,
		get('italic') === true && 'font-style: italic',
		down && `display: flex; flex-direction: column; justify-content: ${down}`,
		lines.length && `text-decoration: ${lines.join(' ')}`
	]
		.filter(Boolean)
		.join('; ');
}

/** A Text's type properties, its Colour and Align, each the theme's at first (`THEME`), for a
    Heading's and a Markdown's: the theme's heading styles, and Markdown's own. */
export function themedText(colours: Choice[]): PropDesc[] {
	const theme: Choice = { value: THEME, get label() { return t('Theme'); } };
	const described = (p: PropDesc): PropDesc => Object.defineProperty(
		keeping(p, { default: THEME, options: [theme, ...(p.options ?? [])] }),
		'description',
		{ get: () => tip('Theme: as the theme draws it'), enumerable: true, configurable: true }
	);
	const styled = new Set(['size', 'weight', 'font', 'line_height', 'letter_spacing']);
	return [
		...TEXT_PROPS.map((p) => (styled.has(p.id) ? described(p) : p)),
		described({ id: 'tone', get name() { return t('Colour'); }, type: 'string', options: colours, edit: 'colour' }),
		described({ id: 'align', get name() { return t('Align'); }, type: 'enum', options: ALIGN_CHOICES }),
		VERTICAL_ALIGN
	];
}

/** Where a component is drawn on a Layout's page: the page's number, from 1, and how many there
    are. The page (`PrintPage.svelte`) gives it as context, a getter, under `PAGE_NUMBER`. */
export interface PageNumber {
	number: number;
	count: number;
}

export const PAGE_NUMBER = Symbol('page number');

/** A Text's or a Markdown's `{page}` and `{pages}` on a page: its number and how many there are
    (docs/editors/layout-editor/pages.md#pages). Elsewhere they're left as written. */
export function numbered(text: string, at: PageNumber | undefined): string {
	if (!at || !text.includes('{page')) return text;
	const n = (v: number) => v.toLocaleString(locale());
	return text.replaceAll('{page}', n(at.number)).replaceAll('{pages}', n(at.count));
}

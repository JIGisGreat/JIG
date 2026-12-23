/* The Theme Editor's fields (docs/editors/theme-editor.md#the-sidebar): what a theme sets, in the
   groups the doc tables them in, each with its name in the language shown. A table of text kept
   in a module, so names are functions. `npm run check` holds the keys to the engine's
   (`theme-keys.ts`, `scripts/themes.mjs`). */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { UNROUNDED, WIDGETS } from './theme-keys.ts';

export interface ThemeField {
	key: string;
	label: () => string;
	/** A text colour's background, which it's warned about lacking contrast with. */
	on?: string;
	/** The contrast it needs: 4.5 for text, 3 for what's quieter. */
	needs?: number;
	/** A kind of control's roundness: a token, among its colours. */
	token?: boolean;
}

export interface FieldGroup {
	id: string;
	title: () => string;
	fields: ThemeField[];
	/** A kind of control's: the components of it, as the gallery marks them (`data-kind`). */
	kind?: string;
}

const f = (key: string, label: () => string, on?: string, needs?: number): ThemeField => ({ key, label, on, needs: on ? (needs ?? 4.5) : undefined });

/** Each role, and the palette it's drawn from. */
export const ROLES: ThemeField[] = [
	f('primary', () => t('Primary')),
	f('accent', () => t('Accent')),
	f('success', () => t('Success')),
	f('info', () => t('Information')),
	f('warning', () => t('Warning')),
	f('error', () => t('Error')),
	f('neutral', () => t('Neutral'))
];

const feedback = (kind: string, name: () => string, ground: () => string, text: () => string): ThemeField[] => [
	f(`feedback-${kind}`, name),
	f(`feedback-${kind}-subtle`, ground),
	f(`feedback-${kind}-text`, text, `feedback-${kind}-subtle`)
];

/** The colours, each set on the side shown. */
export const COLOUR_GROUPS: FieldGroup[] = [
	{
		id: 'primary', title: () => t('Primary and Accent'), fields: [
			f('primary', () => t('Primary')),
			f('primary-subtle', () => t('Faint Primary')),
			f('accent', () => t('Accent')),
			f('accent-subtle', () => t('Faint Accent'))
		]
	},
	{
		id: 'text', title: () => t('Text'), fields: [
			f('text-primary', () => t('Text'), 'bg-base'),
			f('text-secondary', () => t('Quiet Text'), 'bg-base'),
			f('text-tertiary', () => t('Faint Text'), 'bg-base', 3),
			f('text-on-primary', () => t('Text on Primary'), 'primary'),
			f('text-input', () => t('Typed Text'), 'bg-base'),
			f('text-inverse', () => t('Inverse Text'), 'bg-inverse'),
			f('text-link', () => t('Link'), 'bg-base'),
			f('text-link-hover', () => t('Link Pointed At'), 'bg-base'),
			f('text-link-visited', () => t('Link Visited'), 'bg-base'),
			f('text-disabled', () => t('Disabled Text (not used yet)'))
		]
	},
	{
		id: 'background', title: () => t('Background'), fields: [
			f('bg-base', () => t('Base')),
			f('bg-subtle', () => t('Subtle')),
			f('bg-surface', () => t('Surface')),
			f('bg-surface-raised', () => t('Raised Surface')),
			f('bg-inverse', () => t('Inverse')),
			f('bg-overlay', () => t('Overlay')),
			f('bg-shadow', () => t('Shadow'))
		]
	},
	{
		id: 'border', title: () => t('Border'), fields: [
			f('border-default', () => t('Border')),
			f('border-hover', () => t('Border Pointed At')),
			f('border-strong', () => t('Strong Border')),
			f('border-focus', () => t('Focus')),
			f('border-error', () => t('Error'))
		]
	},
	{
		id: 'state', title: () => t('State'), fields: [
			f('state-hover', () => t('Pointed At')),
			f('state-pressed', () => t('Pressed')),
			f('state-selected', () => t('Selected')),
			f('state-highlight', () => t('Highlight')),
			f('state-focus-ring', () => t('Focus Ring')),
			f('state-disabled-bg', () => t('Disabled')),
			f('state-disabled-text', () => t('Disabled Text')),
			f('state-skeleton', () => t('Loading (not used yet)'))
		]
	},
	{
		id: 'feedback', title: () => t('Feedback'), fields: [
			...feedback('error', () => t('Error'), () => t('Error Ground'), () => t('Error Text')),
			...feedback('warning', () => t('Warning'), () => t('Warning Ground'), () => t('Warning Text')),
			...feedback('success', () => t('Success'), () => t('Success Ground'), () => t('Success Text')),
			...feedback('info', () => t('Information'), () => t('Information Ground'), () => t('Information Text')),
			...feedback('undetermined', () => t('Undetermined'), () => t('Undetermined Ground'), () => t('Undetermined Text'))
		]
	},
	{
		id: 'charts', title: () => t('Ratings and Charts'), fields: [
			f('star', () => t('Stars')),
			f('chart-1', () => t('Series {n}', { n: 1 })),
			f('chart-2', () => t('Series {n}', { n: 2 })),
			f('chart-3', () => t('Series {n}', { n: 3 })),
			f('chart-4', () => t('Series {n}', { n: 4 })),
			f('chart-5', () => t('Series {n}', { n: 5 })),
			f('chart-6', () => t('Series {n}', { n: 6 })),
			f('chart-7', () => t('Series {n}', { n: 7 })),
			f('chart-8', () => t('Series {n}', { n: 8 })),
			f('chart-low', () => t('Scale’s Low End')),
			f('chart-high', () => t('Scale’s High End'))
		]
	}
];

/** The tokens, the same on both sides. */
export const TOKEN_GROUPS: FieldGroup[] = [
	{
		id: 'sizes', title: () => t('Sizes'), fields: [
			f('radius-base', () => t('Radius (rem)')),
			f('radius-factor', () => t('Radius Ratio')),
			f('space-base', () => t('Space (rem)')),
			f('space-factor', () => t('Space Ratio')),
			f('font-size-base', () => t('Text Size (rem)')),
			f('font-size-factor', () => t('Type Ratio')),
			f('border-width-sm', () => t('Thin Border (px)')),
			f('border-width-md', () => t('Medium Border (px)')),
			f('border-width-lg', () => t('Heavy Border (px)'))
		]
	},
	{
		id: 'fonts', title: () => t('Fonts'), fields: [
			f('font-family-display', () => t('Headings')),
			f('font-family-body', () => t('Body')),
			f('font-family-mono', () => t('Code')),
			f('font-family-quote', () => t('Quotations'))
		]
	},
	{
		id: 'shadows', title: () => t('Shadows'), fields: [
			f('shadow-xs', () => t('Faintest (not used yet)')),
			f('shadow-sm', () => t('Small')),
			f('shadow-md', () => t('Medium')),
			f('shadow-lg', () => t('Large')),
			f('shadow-xl', () => t('Extra Large (not used yet)')),
			f('shadow-2xl', () => t('Largest (not used yet)')),
			f('shadow-inner', () => t('Inset (not used yet)'))
		]
	}
];

/** Each part of a kind of control, by its name in Blender's Themes. */
const PART_LABELS: Record<string, () => string> = {
	outline: () => t('Outline'),
	inner: () => t('Inner'),
	'inner-selected': () => t('Inner Selected'),
	item: () => t('Item'),
	text: () => t('Text'),
	'text-selected': () => t('Text Selected')
};

/** A text part's ground, which it's warned about lacking contrast with. */
const ON: Record<string, string> = { text: 'inner', 'text-selected': 'inner-selected' };

/** A kind of control's group: the parts it draws (`keys.json`), then its roundness, unless the
    browser draws its shape (a scroll bar). Its text is
    warned about lacking contrast with its Inner, unless it's drawn `beside` the control (a
    checkbox's label) rather than on it. */
const kind = (id: string, title: () => string, beside = false): FieldGroup => ({
	id: `kind-${id}`, title, kind: id, fields: [
		...Object.keys(WIDGETS[id] ?? {}).map((part) => f(`${id}-${part}`, PART_LABELS[part], beside ? undefined : ON[part] && `${id}-${ON[part]}`)),
		...(UNROUNDED.has(id) ? [] : [{ key: `${id}-roundness`, label: () => t('Roundness'), token: true }])
	]
});

/** Each kind of control's colours on the side shown, and its roundness (docs/library/themes.md#controls). */
export const CONTROL_GROUPS: FieldGroup[] = [
	kind('button', () => t('Buttons')),
	kind('button-primary', () => t('Primary Buttons')),
	kind('button-tool', () => t('Tool Buttons')),
	kind('field', () => t('Text Fields')),
	kind('number', () => t('Number Fields')),
	kind('pulldown', () => t('Pulldowns')),
	kind('checkbox', () => t('Checkboxes'), true),
	kind('radio', () => t('Radio Buttons')),
	kind('segmented', () => t('Segmented Controls')),
	kind('switch', () => t('Switches'), true),
	kind('slider', () => t('Sliders'), true),
	kind('progress', () => t('Progress Bars'), true),
	kind('box', () => t('Boxes')),
	kind('menu', () => t('Menus')),
	kind('menu-item', () => t('Menu Items')),
	kind('pie', () => t('Pie Menus')),
	kind('tooltip', () => t('Tooltips')),
	kind('scrollbar', () => t('Scroll Bars')),
	kind('list-item', () => t('List Items')),
	kind('tab', () => t('Tabs')),
	kind('tag', () => t('Badges and Tags')),
	kind('compact', () => t('Compact Controls'))
];

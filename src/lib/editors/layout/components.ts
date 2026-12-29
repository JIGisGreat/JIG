/* Component descriptors (docs/editors/layout-editor/layout-document.md#component-descriptors): what
   each component a widget is built from takes (its properties, typed with socket types), gives (a
   control's value) and fires (a Button's press). The Layout Editor draws its Add menu and property
   panels from them, as the node editor draws nodes from node descriptors. The components are the
   design system's own; this is the one registry the editor owns, because the components are
   here. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { REQUIRES } from './checks.ts';
import { TEXT_COLOURS } from './colours.ts';
import { CONTROLS } from './controls.ts';
import { DISPLAY } from './display.ts';
import { IMAGE, MEDIA, MEDIA_LAYOUT } from './media.ts';
import { keeping, layoutProps, SPACES, type Within } from './layout.ts';
import { withSource } from './post-list.ts';
import { TEXT_COMPONENTS } from './text-components.ts';

export type ComponentGroup = 'Layout' | 'Display' | 'Controls';

/** A group's categories, in the Add menu's order: each a submenu of its group's, but for one
    that's `flat`, whose components are the group's own first items (Display's Text and Heading,
    two steps from Add). */
export const CATEGORIES: Record<ComponentGroup, { id: string; label: () => string; flat?: boolean }[]> = {
	Layout: [{ id: 'arrange', label: () => t('Arrange') }, { id: 'panels', label: () => t('Panels') }],
	Display: [
		{ id: 'text', label: () => t('Text'), flat: true }, { id: 'status', label: () => t('Status') }, { id: 'data', label: () => t('Data') },
		{ id: 'lists', label: () => t('Lists') }, { id: 'media', label: () => t('Media') }
	],
	Controls: [
		{ id: 'actions', label: () => t('Actions') }, { id: 'text', label: () => t('Text') }, { id: 'choice', label: () => t('Choice') },
		{ id: 'number', label: () => t('Number') }, { id: 'datetime', label: () => t('Date and Time') }, { id: 'files', label: () => t('Files') },
		{ id: 'navigation', label: () => t('Navigation') }
	]
};

export interface Choice {
	value: string;
	label: string;
}

export interface PropDesc {
	id: string;
	name: string;
	/** A socket type id: its widget edits a static value, and values convert to it. */
	type: string;
	default?: unknown;
	/** For `enum`. */
	options?: Choice[];
	multiline?: boolean;
	/** For a number: the least it takes. */
	min?: number;
	/** For a number: the most it takes. */
	max?: number;
	/** For text: `file_path` picks one with the file dialog, as a node's path input does. For a
	    number: `percentage` or `pixel` draws it as a slider. */
	subtype?: 'file_path' | 'percentage' | 'pixel';
	/** A `file_path` that's a picture: its dialog offers the image resources too, and one picked
	    is kept by its reference, `image:<id>`, so renaming or filing it leaves it shown. */
	picture?: 'shown';
	/** Edited with the icon picker, or as a colour (`./colours.ts`: `options` are the theme's,
	    and Custom the user's own), or as background effects' stack (`./EffectsField.svelte`). */
	edit?: 'icon' | 'colour' | 'fill' | 'background' | 'border' | 'shape' | 'link' | 'links' | 'effects';
	/** Shown only while another property is set to a value here (a Custom Ratio while the Aspect
	    Ratio is Custom), or to any but `not`, or bound to come from elsewhere. */
	when?: { prop: string; is?: string; not?: string | string[] };
	/** Shown only for a component in one of these (a Grid's spans). */
	within?: Within[];
	/** Shown only in a layout that isn't a site's own (not a Page or a Web Template): a Posts
	    list's Site, which a site's page takes from its site. */
	off_site?: boolean;
	/** In the Layout section (./layout.ts), which every component has. */
	layout?: boolean;
	description?: string;
}

export interface EventDesc {
	id: string;
	name: string;
}

export interface ComponentDesc {
	type: string;
	label: string;
	icon: string;
	group: ComponentGroup;
	/** Its submenu in its group's: one of `CATEGORIES`' ids for the group. */
	category: string;
	description: string;
	/** Holds other components. */
	container?: boolean;
	props: PropDesc[];
	/** A control: the socket type of the value it holds, which bindings can read. Its `value`
	    property is where it starts. */
	value?: string;
	/** A control's value from where it starts: a list from the commas its Starts With holds. */
	start?: (v: unknown) => unknown;
	/** A control whose value is kept out of the run's record and the log (a password's): the
	    inputs it's bound to are sent as `secret`
	    (docs/editors/layout-editor/running-and-rendering.md#running). */
	secret?: boolean;
	events?: EventDesc[];
	/** Offered by the Add menu's Widget submenu, one per widget, rather than among its group's. */
	nested?: boolean;
	/** Shows another widget (`widget`), its parameters bound in `params`: a Widget, and a Repeat
	    (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget). */
	shows?: boolean;
}

const choices = (...pairs: [string, () => string][]): Choice[] => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

/** A container's Gap, on the spacing scale or Custom. */
const GAP: PropDesc[] = [
	{ id: 'gap', get name() { return t('Gap'); }, type: 'enum', default: 'xs', options: SPACES },
	{ id: 'custom_gap', get name() { return t('Custom Gap'); }, type: 'int', default: 8, min: 0, when: { prop: 'gap', is: 'custom' }, get description() { return tip('In pixels'); } }
];
const ALIGN = choices(['stretch', () => t('Stretch')], ['start', () => t('Start')], ['center', () => t('Centre')], ['end', () => t('End')]);

/** Where what's inside sits along a Row or Column, or Fill to grow it to share the free space. */
const justify = (at: string): PropDesc => ({
	id: 'justify', get name() { return t('Justify'); }, type: 'enum', default: at,
	options: choices(['fill', () => t('Fill')], ['start', () => t('Start')], ['center', () => t('Centre')], ['end', () => t('End')], ['between', () => t('Space Between')], ['around', () => t('Space Around')], ['evenly', () => t('Space Evenly')]),
	get description() { return tip('Where what’s inside sits along it, or Fill to share its free space'); }
});

const OWN: ComponentDesc[] = [
	// ── Layout ───────────────────────────────────────────────────────────────
	{
		type: 'column',
		get label() { return t('Column'); },
		icon: 'lucide:rows-3',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('Components one under another'); },
		container: true,
		props: [
			...GAP,
			{ id: 'align', get name() { return t('Align'); }, type: 'enum', default: 'stretch', options: ALIGN },
			justify('start')
		]
	},
	{
		type: 'row',
		get label() { return t('Row'); },
		icon: 'lucide:columns-3',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('Components side by side, wrapping when there’s no room'); },
		container: true,
		props: [
			...GAP,
			{ id: 'align', get name() { return t('Align'); }, type: 'enum', default: 'center', options: ALIGN },
			justify('fill'),
			{ id: 'wrap', get name() { return t('Wrap'); }, type: 'bool', default: true }
		]
	},
	{
		type: 'grid',
		get label() { return t('Grid'); },
		icon: 'lucide:layout-grid',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('Components in equal columns'); },
		container: true,
		props: [
			{ id: 'columns', get name() { return t('Columns'); }, type: 'int', default: 2, min: 1 },
			{ id: 'phone_columns', get name() { return t('Columns on a Phone'); }, type: 'int', default: 1, min: 1, get description() { return tip('Its columns on a site’s page narrower than 600 pixels, no more than Columns; a span takes no more of them'); } },
			{
				id: 'row_height', get name() { return t('Row Height'); }, type: 'enum', default: 'auto',
				options: choices(['auto', () => t('Fit')], ['equal', () => t('Equal')], ['custom', () => t('Custom')]), get description() { return tip('Each row as tall as it needs, all as tall as the tallest, or in pixels'); }
			},
			{ id: 'custom_row_height', get name() { return t('Custom Row Height'); }, type: 'int', default: 120, min: 0, when: { prop: 'row_height', is: 'custom' }, get description() { return tip('In pixels'); } },
			...GAP
		]
	},
	{
		type: 'stack',
		get label() { return t('Stack'); },
		icon: 'lucide:layers',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('Components in layers, each over the one before: text over a picture'); },
		container: true,
		props: []
	},
	{
		type: 'card',
		get label() { return t('Card'); },
		icon: 'lucide:square',
		group: 'Layout',
		category: 'panels',
		get description() { return tip('Components on a card, with a title'); },
		container: true,
		props: [{ id: 'title', get name() { return t('Title'); }, type: 'string', default: '' }]
	},
	{
		type: 'tabs',
		get label() { return t('Tabs'); },
		icon: 'lucide:panel-top',
		group: 'Layout',
		category: 'panels',
		get description() { return tip('One component per tab: the first tab shows the first component inside'); },
		container: true,
		props: [{ id: 'labels', get name() { return t('Tabs'); }, type: 'string', default: 'One, Two', get description() { return tip('The tabs’ names, separated by commas'); } }]
	},
	{
		type: 'spacer',
		get label() { return t('Spacer'); },
		icon: 'lucide:move-horizontal',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('Space in a row or column: the free space, pushing what’s after it to the end, or a size'); },
		props: [
			{ id: 'size', get name() { return t('Size'); }, type: 'enum', default: 'fill', options: [{ value: 'fill', get label() { return t('Fill'); } }, ...SPACES.filter((s) => s.value !== 'none')] },
			{ id: 'custom_size', get name() { return t('Custom Size'); }, type: 'int', default: 16, min: 0, when: { prop: 'size', is: 'custom' }, get description() { return tip('In pixels'); } }
		]
	},
	{
		type: 'slot',
		get label() { return t('Slot'); },
		icon: 'lucide:square-dashed',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('In a web template, where a page’s own components go, or a post’s Body: named, Content first'); },
		props: [
			{ id: 'name', get name() { return t('Name'); }, type: 'string', default: 'Content', get description() { return tip('What a page’s components name to fill it: one naming none fills Content, or the first slot'); } }
		]
	},

	// ── Display ──────────────────────────────────────────────────────────────
	...TEXT_COMPONENTS,
	{
		type: 'stat',
		get label() { return t('Stat'); },
		icon: 'lucide:gauge',
		group: 'Display',
		category: 'data',
		get description() { return tip('A number with a label'); },
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Label' },
			{ id: 'value', get name() { return t('Value'); }, type: 'string', default: '0' },
			{ id: 'unit', get name() { return t('Unit'); }, type: 'string', default: '' },
			{ id: 'trend', get name() { return t('Trend'); }, type: 'enum', default: 'none', options: choices(['none', () => t('None')], ['up', () => t('Up')], ['down', () => t('Down')], ['neutral', () => t('Flat')]) },
			{ id: 'change', get name() { return t('Change'); }, type: 'string', default: '', get description() { return tip('Shown beside the trend: “+4%”'); } }
		]
	},
	{
		type: 'badge',
		get label() { return t('Badge'); },
		icon: 'lucide:tag',
		group: 'Display',
		category: 'text',
		get description() { return tip('A short label in a colour'); },
		props: [
			{ id: 'text', get name() { return t('Text'); }, type: 'string', default: 'Badge' },
			{
				id: 'colour', get name() { return t('Colour'); }, type: 'enum', default: 'neutral',
				options: choices(['neutral', () => t('Neutral')], ['primary', () => t('Primary')], ['accent', () => t('Accent')], ['success', () => t('Success')], ['info', () => t('Info')], ['warning', () => t('Warning')], ['error', () => t('Error')])
			}
		]
	},
	{
		type: 'progress',
		get label() { return t('Progress'); },
		icon: 'lucide:loader',
		group: 'Display',
		category: 'data',
		get description() { return tip('A bar filled to a percentage'); },
		props: [
			{ id: 'value', get name() { return t('Percent'); }, type: 'float', default: 50 },
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: '' },
			{ id: 'show', get name() { return t('Show Value'); }, type: 'bool', default: true }
		]
	},
	IMAGE,
	{
		type: 'icon',
		get label() { return t('Icon'); },
		icon: 'lucide:smile',
		group: 'Display',
		category: 'media',
		get description() { return tip('An icon, in a size and colour'); },
		props: [
			{ id: 'icon', get name() { return t('Icon'); }, type: 'string', default: 'lucide:star', edit: 'icon' },
			{ id: 'size', get name() { return t('Size'); }, type: 'int', default: 24, min: 8, get description() { return tip('In pixels'); } },
			{ id: 'colour', get name() { return t('Colour'); }, type: 'string', default: 'primary', options: TEXT_COLOURS, edit: 'colour' }
		]
	},
	{
		type: 'table',
		get label() { return t('Table'); },
		icon: 'lucide:table',
		group: 'Display',
		category: 'lists',
		get description() { return tip('Rows of a list of objects, as columns'); },
		props: [
			{ id: 'rows', get name() { return t('Rows'); }, type: 'json', default: [] },
			{ id: 'columns', get name() { return t('Columns'); }, type: 'string', default: '', get description() { return tip('Fields to show, separated by commas; empty shows the first row’s'); } }
		]
	},
	{
		type: 'list',
		get label() { return t('List'); },
		icon: 'lucide:list',
		group: 'Display',
		category: 'lists',
		get description() { return tip('Each item of a list on a line'); },
		props: [
			{ id: 'items', get name() { return t('Items'); }, type: 'json', default: [] },
			{ id: 'numbered', get name() { return t('Numbered'); }, type: 'bool', default: false }
		]
	},

	...MEDIA_LAYOUT,

	...DISPLAY,

	...MEDIA,

	...CONTROLS,

	// ── Another widget (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget) ──
	{
		type: 'widget',
		get label() { return t('Widget'); },
		icon: 'lucide:app-window',
		group: 'Layout',
		category: '',
		get description() { return tip('Another widget, its parameters bound here'); },
		nested: true,
		shows: true,
		props: []
	},
	// ── One for each item (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item) ──
	{
		type: 'repeat',
		get label() { return t('Repeat'); },
		icon: 'lucide:repeat',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('The components inside it, or another widget, for each item of a list'); },
		container: true,
		shows: true,
		props: [
			{ id: 'items', get name() { return t('Items'); }, type: 'json', default: [], get description() { return tip('A list: the components inside show each item’s fields by Item bindings, or a widget’s parameters of the same name take them'); } },
			{
				id: 'direction', get name() { return t('Direction'); }, type: 'enum', default: 'column',
				options: choices(['column', () => t('Column')], ['row', () => t('Row')], ['grid', () => t('Grid')])
			},
			{ id: 'columns', get name() { return t('Columns'); }, type: 'int', default: 2, min: 1, when: { prop: 'direction', is: 'grid' } },
			{ id: 'phone_columns', get name() { return t('Columns on a Phone'); }, type: 'int', default: 1, min: 1, when: { prop: 'direction', is: 'grid' }, get description() { return tip('Its columns on a site’s page narrower than 600 pixels, no more than Columns'); } },
			...GAP
		]
	}
];

/** A control that can hold nothing: whether its widget's events wait for something in it
    (./checks.ts). */
const REQUIRED: PropDesc = { id: 'required', get name() { return t('Required'); }, type: 'bool', default: false, get description() { return tip('Events that read it wait until it holds something'); } };

/** Each with its own properties (a list's Source among them, ./post-list.ts), Required for a
    control that takes it, then its Layout's. */
export const COMPONENTS: ComponentDesc[] = OWN.map((c) => keeping(c, { props: [...withSource(c.type, c.props), ...(REQUIRES.has(c.type) ? [REQUIRED] : []), ...layoutProps(c.type)] }));

export const COMPONENT: Record<string, ComponentDesc> = Object.fromEntries(COMPONENTS.map((c) => [c.type, c]));

export const GROUPS: ComponentGroup[] = ['Layout', 'Display', 'Controls'];

/** A component type the editor doesn't know (made by a newer version of JIG): drawn as a note. */
export const UNKNOWN: ComponentDesc = { type: 'unknown', get label() { return t('Unknown'); }, icon: 'lucide:circle-help', group: 'Display', category: '', description: '', props: [] };

export const describe = (type: string): ComponentDesc => COMPONENT[type] ?? UNKNOWN;

/** Whether components can go inside this one: a container, but a Repeat only while it repeats
    its own rather than a widget
    (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item). */
export const holds = (c: { type: string; widget?: string | null } | undefined): boolean =>
	!!c && !!COMPONENT[c.type]?.container && !(c.type === 'repeat' && c.widget);

/** Whether a component of this type shows another widget: a Widget or a Repeat. */
export const showsWidget = (type: string): boolean => !!COMPONENT[type]?.shows;

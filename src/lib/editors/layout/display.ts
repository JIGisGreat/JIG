/* The design system's display components as a widget's
   (docs/editors/layout-editor/layout-document.md): their descriptors (./components.ts), in the Add
   menu's order, drawn by ./DisplayWidget.svelte. Kept apart from the first components only for
   length; a Divider is Layout's, the rest Display's, a Shape among the media. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { FIRST_CHART } from './chart-starts.ts';
import { SHAPE_COLOURS, TEXT_COLOURS } from './colours.ts';
import type { Choice, ComponentDesc, PropDesc } from './components.ts';

const choices = (...pairs: [string, () => string][]): Choice[] => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

const FEEDBACK = choices(['info', () => t('Info')], ['success', () => t('Success')], ['warning', () => t('Warning')], ['error', () => t('Error')]);
const ITEM_COLOURS = choices(['default', () => t('Normal')], ...FEEDBACK.map((c): [string, () => string] => [c.value, () => c.label]));

const LIST: PropDesc = { id: 'items', get name() { return t('Items'); }, type: 'json', default: [], get description() { return tip('A list: each item’s fields are read by name, or text'); } };
const TITLE = (at: string): PropDesc => ({ id: 'title', get name() { return t('Title'); }, type: 'string', default: at });
const DESCRIPTION: PropDesc = { id: 'description', get name() { return t('Description'); }, type: 'string', default: '', multiline: true };
const PIXELS = (id: string, name: () => string, at: number, min = 8): PropDesc => ({ id, get name() { return name(); }, type: 'int', default: at, min, get description() { return tip('In pixels'); } });
const COLOUR = (at: string): PropDesc => ({ id: 'colour', get name() { return t('Colour'); }, type: 'string', default: at, options: TEXT_COLOURS, edit: 'colour' });
const PICTURE: PropDesc = { id: 'picture', get name() { return t('Picture'); }, type: 'string', default: '', get description() { return tip('An http(s) address, or a path in the files folder'); } };
/** Where it goes when clicked (docs/editors/layout-editor/components/links.md#links): an Image's too. */
export const LINK: PropDesc = { id: 'link', get name() { return t('Link'); }, type: 'string', default: '', edit: 'link', get description() { return tip('A web address, opened in a new tab, or a page of the site, opened in the same tab once published'); } };

export const DISPLAY: ComponentDesc[] = [
	// ── Layout ───────────────────────────────────────────────────────────────
	{
		type: 'divider',
		get label() { return t('Divider'); },
		icon: 'lucide:minus',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('A line between what’s above it and below'); },
		props: [
			{ id: 'thickness', get name() { return t('Thickness'); }, type: 'enum', default: 'sm', options: choices(['sm', () => t('Thin')], ['md', () => t('Medium')], ['lg', () => t('Thick')]) },
			{ id: 'colour', get name() { return t('Colour'); }, type: 'enum', default: 'normal', options: choices(['normal', () => t('Normal')], ['primary', () => t('Primary')], ['accent', () => t('Accent')]) }
		]
	},

	// ── Status ───────────────────────────────────────────────────────────────
	{
		type: 'alert',
		get label() { return t('Alert'); },
		icon: 'lucide:triangle-alert',
		group: 'Display',
		category: 'status',
		get description() { return tip('A message in a feedback colour, with an action to run'); },
		props: [
			{ id: 'variant', get name() { return t('Kind'); }, type: 'enum', default: 'info', options: FEEDBACK },
			TITLE('Title'),
			DESCRIPTION,
			{ id: 'action', get name() { return t('Action Label'); }, type: 'string', default: '', get description() { return tip('Shown as a link that fires Action; empty for none'); } }
		],
		events: [{ id: 'action', get name() { return t('Action'); } }]
	},
	{
		type: 'callout',
		get label() { return t('Callout'); },
		icon: 'lucide:message-square-warning',
		group: 'Display',
		category: 'status',
		get description() { return tip('A note set apart, with an icon for its kind'); },
		props: [
			{ id: 'variant', get name() { return t('Kind'); }, type: 'enum', default: 'neutral', options: [{ value: 'neutral', get label() { return t('Neutral'); } }, ...FEEDBACK] },
			TITLE('Title'),
			DESCRIPTION
		]
	},
	{
		type: 'emptystate',
		get label() { return t('Empty State'); },
		icon: 'lucide:inbox',
		group: 'Display',
		category: 'status',
		get description() { return tip('What shows when there’s nothing: an icon, a title and a line'); },
		props: [
			{ id: 'icon', get name() { return t('Icon'); }, type: 'string', default: 'lucide:inbox', edit: 'icon' },
			TITLE('Nothing here yet'),
			DESCRIPTION
		]
	},
	{
		type: 'spinner',
		get label() { return t('Spinner'); },
		icon: 'lucide:loader-circle',
		group: 'Display',
		category: 'status',
		get description() { return tip('A turning ring: something is on its way'); },
		props: [PIXELS('size', () => t('Size'), 24), COLOUR('accent')]
	},

	// ── Data ─────────────────────────────────────────────────────────────────
	{
		type: 'meter',
		get label() { return t('Meter'); },
		icon: 'lucide:gauge',
		group: 'Display',
		category: 'data',
		get description() { return tip('A value in a range, coloured by whether it’s good: disk space, a score'); },
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: '' },
			{ id: 'value', get name() { return t('Value'); }, type: 'float', default: 50 },
			{ id: 'min', get name() { return t('Min'); }, type: 'float', default: 0 },
			{ id: 'max', get name() { return t('Max'); }, type: 'float', default: 100 },
			{ id: 'low', get name() { return t('Low'); }, type: 'float', default: 25, get description() { return tip('Up to here is low'); } },
			{ id: 'high', get name() { return t('High'); }, type: 'float', default: 75, get description() { return tip('From here on is high'); } },
			{
				id: 'better', get name() { return t('Best'); }, type: 'enum', default: 'high',
				options: choices(['high', () => t('High')], ['middle', () => t('Middle')], ['low', () => t('Low')]), get description() { return tip('Which part is good, in green; the far one is bad, in red'); }
			},
			{ id: 'show', get name() { return t('Show Value'); }, type: 'bool', default: true },
			{ id: 'unit', get name() { return t('Unit'); }, type: 'string', default: '', get description() { return tip('Shown after the value: “%”, “ GB”'); } }
		]
	},
	{
		type: 'progressring',
		get label() { return t('Progress Ring'); },
		icon: 'lucide:circle-dashed',
		group: 'Display',
		category: 'data',
		get description() { return tip('A ring filled to a value out of a most'); },
		props: [
			{ id: 'value', get name() { return t('Value'); }, type: 'float', default: 50 },
			{ id: 'max', get name() { return t('Max'); }, type: 'float', default: 100 },
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: '', get description() { return tip('In the middle; empty shows the percentage'); } },
			{ id: 'show', get name() { return t('Show Label'); }, type: 'bool', default: true },
			PIXELS('size', () => t('Size'), 64, 16),
			PIXELS('thickness', () => t('Thickness'), 6, 1),
			COLOUR('accent')
		]
	},
	{
		type: 'stars',
		get label() { return t('Stars'); },
		icon: 'lucide:star',
		group: 'Display',
		category: 'data',
		get description() { return tip('A score as stars, halves too, read only; Rating is the one to set'); },
		props: [
			{ id: 'value', get name() { return t('Value'); }, type: 'float', default: 4 },
			{ id: 'max', get name() { return t('Stars'); }, type: 'int', default: 5, min: 1 },
			{ id: 'count', get name() { return t('Count'); }, type: 'int', default: 0, min: 0, get description() { return tip('How many it’s from, shown after it; 0 for none'); } },
			PIXELS('size', () => t('Size'), 16)
		]
	},
	{
		type: 'chart',
		get label() { return t('Chart'); },
		icon: 'lucide:chart-column',
		group: 'Display',
		category: 'data',
		get description() { return tip('A chart or graph: one a data source’s Chart node made, or one written here from a starting point'); },
		props: [
			{
				id: 'chart', get name() { return t('Chart'); }, type: 'chart', default: FIRST_CHART,
				get description() { return tip('An Apache ECharts option: bind a Chart node’s output, or start from one here and write on'); }
			},
			{
				...LIST, id: 'data', get name() { return t('Data'); },
				get description() { return tip('Rows the chart is drawn from, as its dataset: each series takes the next column. Empty keeps the chart’s own'); }
			},
			PIXELS('chart_height', () => t('Chart Height'), 240, 80),
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: '', get description() { return tip('What it shows, for screen readers'); } }
		]
	},

	// ── Lists ────────────────────────────────────────────────────────────────
	{
		type: 'timeline',
		get label() { return t('Timeline'); },
		icon: 'lucide:git-commit-vertical',
		group: 'Display',
		category: 'lists',
		get description() { return tip('Events in order down a line: each a Title, Date, Description, Icon and Colour'); },
		props: [LIST, { id: 'compact', get name() { return t('Compact'); }, type: 'bool', default: true }]
	},
	{
		type: 'feeditem',
		get label() { return t('Feed Item'); },
		icon: 'lucide:bell',
		group: 'Display',
		category: 'lists',
		get description() { return tip('One entry of a feed: who or what, a title, a line and when'); },
		props: [
			TITLE('Title'),
			{ id: 'body', get name() { return t('Body'); }, type: 'string', default: '', multiline: true },
			{ id: 'time', get name() { return t('Time'); }, type: 'string', default: '', get description() { return tip('Shown as written: “2 hours ago”'); } },
			{ id: 'name', get name() { return t('Name'); }, type: 'string', default: '', get description() { return tip('Shown as an avatar, its initial or Picture, instead of the icon'); } },
			PICTURE,
			{ id: 'icon', get name() { return t('Icon'); }, type: 'string', default: 'lucide:bell', edit: 'icon' },
			{ id: 'variant', get name() { return t('Colour'); }, type: 'enum', default: 'default', options: ITEM_COLOURS },
			{ id: 'read', get name() { return t('Read'); }, type: 'bool', default: true, get description() { return tip('Off marks it unread, with a dot'); } },
			LINK
		]
	},
	{
		type: 'linklist',
		get label() { return t('Link List'); },
		icon: 'lucide:link',
		group: 'Display',
		category: 'lists',
		get description() { return tip('Links, each a Label, Link, Icon and Badge: a web address in a new tab, or a page of the site; bound to Pages, a site’s menu'); },
		props: [
			{ ...LIST, edit: 'links', get description() { return tip('Its links, each a Label and a Link; or a list bound to it, its items’ fields read by name'); } },
			{ id: 'direction', get name() { return t('Direction'); }, type: 'enum', default: 'down', options: choices(['down', () => t('Down')], ['across', () => t('Across')]), get description() { return tip('One under another, or side by side as a menu'); } },
			{ id: 'divided', get name() { return t('Divided'); }, type: 'bool', default: false },
			{ id: 'compact', get name() { return t('Compact'); }, type: 'bool', default: true },
			{ id: 'breadcrumbs', get name() { return t('Breadcrumbs'); }, type: 'bool', default: false, get description() { return tip('Drawn as a trail: across, small, a › between, the last as the page it’s on, not a link'); } }
		]
	},
	{
		type: 'taggroup',
		get label() { return t('Tag Group'); },
		icon: 'lucide:tags',
		group: 'Display',
		category: 'lists',
		get description() { return tip('Badges for each item of a list, wrapping: each a Text and Colour'); },
		props: [
			LIST,
			{
				id: 'colour', get name() { return t('Colour'); }, type: 'enum', default: 'neutral', get description() { return tip('For a tag without its own'); },
				options: choices(['neutral', () => t('Neutral')], ['primary', () => t('Primary')], ['accent', () => t('Accent')], ...FEEDBACK.map((c): [string, () => string] => [c.value, () => c.label]))
			}
		]
	},

	// ── Media ────────────────────────────────────────────────────────────────
	{
		type: 'avatar',
		get label() { return t('Avatar'); },
		icon: 'lucide:circle-user',
		group: 'Display',
		category: 'media',
		get description() { return tip('Someone as a picture, their initial or an icon, with a badge'); },
		props: [
			{ id: 'name', get name() { return t('Name'); }, type: 'string', default: 'Ada' },
			PICTURE,
			{ id: 'icon', get name() { return t('Icon'); }, type: 'string', default: 'lucide:user', edit: 'icon', get description() { return tip('Shown with no name or picture'); } },
			PIXELS('size', () => t('Size'), 40, 16),
			{
				id: 'badge', get name() { return t('Badge'); }, type: 'enum', default: 'none',
				options: choices(['none', () => t('None')], ['dot', () => t('Dot')], ['count', () => t('Count')], ['status', () => t('Status')])
			},
			{ id: 'count', get name() { return t('Count'); }, type: 'int', default: 1, min: 0, when: { prop: 'badge', is: 'count' } },
			{
				id: 'status', get name() { return t('Status'); }, type: 'enum', default: 'success', when: { prop: 'badge', is: 'status' },
				options: [...FEEDBACK, { value: 'unknown', get label() { return t('Unknown'); } }]
			}
		]
	},
	{
		type: 'avatargroup',
		get label() { return t('Avatar Group'); },
		icon: 'lucide:users',
		group: 'Display',
		category: 'media',
		get description() { return tip('People as overlapping avatars, each a Name and Picture, the rest counted'); },
		props: [LIST, { id: 'max', get name() { return t('At Most'); }, type: 'int', default: 5, min: 1, get description() { return tip('Shown before the rest are counted'); } }, PIXELS('size', () => t('Size'), 36, 16)]
	},
	{
		type: 'thumbnail',
		get label() { return t('Thumbnail'); },
		icon: 'lucide:image-play',
		group: 'Display',
		category: 'media',
		get description() { return tip('A picture in a frame of a set shape, with a caption and a link'); },
		props: [
			{ ...PICTURE, id: 'src', get name() { return t('Source'); } },
			{ id: 'caption', get name() { return t('Caption'); }, type: 'string', default: '' },
			{
				id: 'ratio', get name() { return t('Aspect Ratio'); }, type: 'enum', default: '16:9',
				options: choices(['1:1', () => t('Square')], ['4:3', () => '4:3'], ['3:2', () => '3:2'], ['16:9', () => '16:9'], ['2:3', () => '2:3'], ['21:9', () => t('Widescreen')])
			},
			{ id: 'rounded', get name() { return t('Rounded'); }, type: 'bool', default: true },
			LINK
		]
	},
	{
		type: 'qrcode',
		get label() { return t('QR Code'); },
		icon: 'lucide:qr-code',
		group: 'Display',
		category: 'media',
		get description() { return tip('Text or an address as a QR code, to scan with a phone'); },
		props: [{ id: 'value', get name() { return t('Text'); }, type: 'string', default: 'https://example.org' }, PIXELS('size', () => t('Size'), 160, 48)]
	},
	{
		type: 'shape',
		get label() { return t('Shape'); },
		icon: 'lucide:shapes',
		group: 'Display',
		category: 'media',
		get description() { return tip('A rectangle, an ellipse or a line, filling its box: a page’s bands, frames and arrows'); },
		props: [
			{ id: 'kind', get name() { return t('Shape'); }, type: 'enum', default: 'rectangle', options: choices(['rectangle', () => t('Rectangle')], ['ellipse', () => t('Ellipse')], ['line', () => t('Line')]) },
			{ id: 'colour', get name() { return t('Colour'); }, type: 'string', default: 'accent', options: SHAPE_COLOURS, edit: 'shape', get description() { return tip('Its fill, or the line’s colour'); } },
			{ id: 'outline', get name() { return t('Outline'); }, type: 'string', default: 'none', options: SHAPE_COLOURS, edit: 'shape', when: { prop: 'kind', not: 'line' } },
			{ id: 'thickness', get name() { return t('Thickness'); }, type: 'int', default: 2, min: 0, get description() { return tip('The line’s or the outline’s, in pixels'); } },
			{ id: 'dashes', get name() { return t('Dashes'); }, type: 'enum', default: 'solid', options: choices(['solid', () => t('Solid')], ['dashed', () => t('Dashed')], ['dotted', () => t('Dotted')]) },
			{ id: 'corners', get name() { return t('Corners'); }, type: 'int', default: 0, min: 0, when: { prop: 'kind', is: 'rectangle' }, get description() { return tip('Rounded, in pixels'); } },
			{
				id: 'direction', get name() { return t('Direction'); }, type: 'enum', default: 'across', when: { prop: 'kind', is: 'line' },
				options: choices(['across', () => t('Across')], ['down', () => t('Down')], ['down-right', () => t('Corner to Corner, Down')], ['up-right', () => t('Corner to Corner, Up')])
			},
			{
				id: 'arrows', get name() { return t('Arrows'); }, type: 'enum', default: 'none', when: { prop: 'kind', is: 'line' },
				options: choices(['none', () => t('None')], ['end', () => t('At the End')], ['start', () => t('At the Start')], ['both', () => t('Both Ends')])
			},
			{ id: 'opacity', get name() { return t('Opacity'); }, type: 'int', default: 100, min: 0, get description() { return tip('In percent: 100 is solid, less shows what’s under it'); } }
		]
	}
];

/** The types ./DisplayWidget.svelte draws. */
export const DRAWN: ReadonlySet<string> = new Set(DISPLAY.map((d) => d.type));

/* The design system's media and its other containers as a widget's
   (docs/editors/layout-editor/layout-document.md): their descriptors (./components.ts), in the Add
   menu's order. The containers (Accordion, Form, Carousel, Masonry Grid) are Layout's, drawn by
   ./ContainerWidget.svelte (a Form by ./FormWidget.svelte); Video, Audio and Map are Display's
   media, drawn by ./MediaWidget.svelte. Calendar Month, which holds a day, is a control
   (./controls.ts). An Image is drawn by ./WidgetNode.svelte
   (docs/editors/layout-editor/components/pictures.md#pictures). */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { Choice, ComponentDesc, PropDesc } from './components.ts';
import { MAX_BLUR, MAX_DIM } from '#lib/app/picture-look.ts';
import { LINK } from './display.ts';
import { aspects, SPACES } from './layout.ts';

const choices = (...pairs: [string, () => string][]): Choice[] => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

const SOURCE = (what: () => string): PropDesc => ({ id: 'src', get name() { return t('Source'); }, type: 'string', default: '', get description() { return what(); } });
const TITLE: PropDesc = { id: 'title', get name() { return t('Title'); }, type: 'string', default: '' };
const LOOP: PropDesc = { id: 'loop', get name() { return t('Loop'); }, type: 'bool', default: false, get description() { return tip('Starts again when it ends'); } };
const RATIO: PropDesc = {
	id: 'ratio', get name() { return t('Aspect Ratio'); }, type: 'enum', default: '16:9',
	options: choices(['16:9', () => '16:9'], ['4:3', () => '4:3'], ['1:1', () => t('Square')], ['21:9', () => t('Widescreen')])
};
const GAP: PropDesc[] = [
	{ id: 'gap', get name() { return t('Gap'); }, type: 'enum', default: 'xs', options: SPACES },
	{ id: 'custom_gap', get name() { return t('Custom Gap'); }, type: 'int', default: 8, min: 0, when: { prop: 'gap', is: 'custom' }, get description() { return tip('In pixels'); } }
];

/** A picture, kept by its reference when it's an image resource, with its Alt Text, a Link (a
    header's logo going home), Opacity and Blur (`#lib/app/picture-look.ts`). */
export const IMAGE: ComponentDesc = {
	type: 'image',
	get label() { return t('Image'); },
	icon: 'lucide:image',
	group: 'Display',
	category: 'media',
	get description() { return tip('A picture from the image resources, the files folder or a web address'); },
	props: [
		{
			id: 'src', get name() { return t('Source'); }, type: 'string', default: '', subtype: 'file_path', picture: 'shown',
			get description() { return tip('An image resource (its reference, image:<id>), a path in the files folder, or an http(s) address'); }
		},
		{
			id: 'alt', get name() { return t('Alt Text'); }, type: 'string', default: '',
			get description() { return tip('What the picture shows, read to those who can’t see it; left empty, it’s taken as only for its look'); }
		},
		LINK,
		{ id: 'fit', get name() { return t('Fit'); }, type: 'enum', default: 'contain', options: choices(['contain', () => t('Whole')], ['cover', () => t('Fill')]) },
		{ id: 'max', get name() { return t('Max Size'); }, type: 'int', default: 0, min: 0, get description() { return tip('Its longer side at most, in pixels; 0 fills the width'); } },
		{ id: 'ratio', get name() { return t('Aspect Ratio'); }, type: 'enum', default: 'auto', options: aspects(() => t('The Picture’s')), get description() { return tip('Width to height; Fit says how the picture fills it'); } },
		{ id: 'custom_ratio', get name() { return t('Custom Ratio'); }, type: 'string', default: '5:4', when: { prop: 'ratio', is: 'custom' }, get description() { return tip('Width to height, as 5:4, 5/4 or 1.25'); } },
		{ id: 'opacity', get name() { return t('Opacity'); }, type: 'int', default: MAX_DIM, min: 0, max: MAX_DIM, subtype: 'percentage', get description() { return tip('How much of it shows, in percent: less lets what’s behind it through'); } },
		{ id: 'blur', get name() { return t('Blur'); }, type: 'int', default: 0, min: 0, max: MAX_BLUR, subtype: 'pixel', get description() { return tip('How much it’s blurred, in pixels, within its box'); } }
	]
};

export const MEDIA_LAYOUT: ComponentDesc[] = [
	{
		type: 'accordion',
		get label() { return t('Accordion'); },
		icon: 'lucide:chevrons-up-down',
		group: 'Layout',
		category: 'panels',
		get description() { return tip('One component per section, each opened by its name: the first section holds the first component inside'); },
		container: true,
		props: [
			{ id: 'labels', get name() { return t('Sections'); }, type: 'string', default: 'One, Two', get description() { return tip('The sections’ names, separated by commas'); } },
			{ id: 'first', get name() { return t('First Open'); }, type: 'bool', default: true, get description() { return tip('The first section starts open'); } },
			{ id: 'several', get name() { return t('Several Open'); }, type: 'bool', default: false, get description() { return tip('Opening a section leaves the others open; off, it closes them'); } }
		]
	},
	{
		type: 'form',
		get label() { return t('Form'); },
		icon: 'lucide:send',
		group: 'Layout',
		category: 'panels',
		get description() { return tip('Fields to fill in and a button to send them: on a published page, sent into the site’s submissions table'); },
		container: true,
		props: [
			{ id: 'name', get name() { return t('Name'); }, type: 'string', default: 'Contact', get description() { return tip('What its submissions are named in the table, and what a Form Submitted trigger matches'); } },
			{ id: 'submit', get name() { return t('Button'); }, type: 'string', default: 'Send' },
			{ id: 'message', get name() { return t('Thank You'); }, type: 'string', default: 'Thanks, it’s on its way.', multiline: true, get description() { return tip('Shown under it once it’s sent, on a published page'); } },
			{ id: 'then', get name() { return t('Then Go To'); }, type: 'string', default: '', edit: 'link', get description() { return tip('Where a visitor goes once it’s sent: a page of the site, followed when it moves, or a web address; empty stays on this one, its Thank You shown'); } }
		],
		events: [{ id: 'submit', get name() { return t('Submit'); } }]
	},
	{
		type: 'carousel',
		get label() { return t('Carousel'); },
		icon: 'lucide:gallery-horizontal',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('Components side by side in a strip that slides, dragged or by its buttons'); },
		container: true,
		props: [
			{ id: 'item_width', get name() { return t('Item Width'); }, type: 'int', default: 224, min: 48, get description() { return tip('Each component’s, in pixels'); } },
			{ id: 'space', get name() { return t('Space Between'); }, type: 'int', default: 16, min: 0, get description() { return tip('In pixels'); } },
			{ id: 'buttons', get name() { return t('Buttons'); }, type: 'bool', default: true, get description() { return tip('Previous and Next under it, while it doesn’t all fit'); } }
		]
	},
	{
		type: 'masonry',
		get label() { return t('Masonry Grid'); },
		icon: 'lucide:layout-dashboard',
		group: 'Layout',
		category: 'arrange',
		get description() { return tip('Components in columns, each under the one before without rows: cards of different heights'); },
		container: true,
		props: [{ id: 'columns', get name() { return t('Columns'); }, type: 'int', default: 3, min: 1 }, ...GAP]
	}
];

export const MEDIA: ComponentDesc[] = [
	{
		type: 'video',
		get label() { return t('Video'); },
		icon: 'lucide:clapperboard',
		group: 'Display',
		category: 'media',
		get description() { return tip('A video to play, from the web or the files folder'); },
		props: [
			SOURCE(() => tip('An http(s) address, or a path in the files folder; one from the web loads when asked')),
			{ id: 'poster', get name() { return t('Poster'); }, type: 'string', default: '', subtype: 'file_path', picture: 'shown', get description() { return tip('A picture shown before it plays'); } },
			TITLE,
			RATIO,
			LOOP
		]
	},
	{
		type: 'audio',
		get label() { return t('Audio'); },
		icon: 'lucide:audio-lines',
		group: 'Display',
		category: 'media',
		get description() { return tip('A recording to play, with its title and artist'); },
		props: [
			SOURCE(() => tip('An http(s) address, or a path in the files folder; one from the web loads when asked')),
			TITLE,
			{ id: 'artist', get name() { return t('Artist'); }, type: 'string', default: '' },
			LOOP
		]
	},
	{
		type: 'map',
		get label() { return t('Map'); },
		icon: 'lucide:map',
		group: 'Display',
		category: 'media',
		get description() { return tip('OpenStreetMap’s map of a place, shown when asked'); },
		props: [
			{ id: 'latitude', get name() { return t('Latitude'); }, type: 'float', default: 43.6532, get description() { return tip('North of the equator, in degrees; south is negative'); } },
			{ id: 'longitude', get name() { return t('Longitude'); }, type: 'float', default: -79.3832, get description() { return tip('East of Greenwich, in degrees; west is negative'); } },
			{ id: 'zoom', get name() { return t('Zoom'); }, type: 'int', default: 13, min: 1, get description() { return tip('From 1, the world, to 19, a street'); } },
			{ id: 'marker', get name() { return t('Marker'); }, type: 'bool', default: true, get description() { return tip('A pin at the place'); } },
			RATIO,
			{ id: 'rounded', get name() { return t('Rounded'); }, type: 'bool', default: true }
		]
	}
];

/** The containers ./ContainerWidget.svelte draws, and the media ./MediaWidget.svelte does. */
export const CONTAINERS: ReadonlySet<string> = new Set(MEDIA_LAYOUT.map((d) => d.type));
export const PLAYED: ReadonlySet<string> = new Set(MEDIA.map((d) => d.type));

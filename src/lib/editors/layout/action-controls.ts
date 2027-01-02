/* The controls that act or step (./components.ts), drawn by ./ActionWidget.svelte: the Icon Button,
   Button Group and Split Button beside the Button (./controls.ts), each firing Press, the Theme
   Switch, the Stepper and Pagination, each holding a number, and the Language Switcher. Kept apart from ./controls.ts for
   length. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { ComponentDesc, EventDesc } from './components.ts';
import { FILL_COLOURS } from './colours.ts';

const choices = (...pairs: [string, () => string][]) => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

const PRESS: EventDesc = { id: 'press', get name() { return t('Press'); } };
const CHANGE: EventDesc = { id: 'change', get name() { return t('Change'); } };

const STYLE = { id: 'variant', get name() { return t('Style'); }, type: 'enum', options: choices(['solid', () => t('Solid')], ['outline', () => t('Outline')], ['ghost', () => t('Plain')]) };
const SIZE = { id: 'size', get name() { return t('Size'); }, type: 'enum', default: 'sm', options: choices(['xs', () => t('Small')], ['sm', () => t('Normal')], ['md', () => t('Large')], ['lg', () => t('Huge')]) };
const COLOUR = { id: 'colour', get name() { return t('Colour'); }, type: 'string', default: 'primary', options: FILL_COLOURS, edit: 'fill' as const };
/** Where a Button goes when pressed (docs/library/sites/publishing.md#links-to-the-sites-pages). */
export const BUTTON_LINK = {
	id: 'link', get name() { return t('Link'); }, type: 'string', default: '', edit: 'link' as const,
	get description() { return tip('Where it goes when pressed: a web address, in a new tab, or a page of the site, which only a published page follows; Press fires all the same'); }
};
const OPTIONS = { get description() { return tip('Separated by commas, or a list: text, or items with a Label and an Icon'); } };

const ICON_BUTTON: ComponentDesc = {
	type: 'iconbutton',
	get label() { return t('Icon Button'); },
	icon: 'lucide:square-mouse-pointer',
	group: 'Controls',
	category: 'actions',
	get description() { return tip('An icon that runs data sources when pressed, or goes to its Link, its Label the tooltip'); },
	props: [
		{ id: 'icon', get name() { return t('Icon'); }, type: 'string', default: 'lucide:play', edit: 'icon' },
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Run', get description() { return tip('Shown as its tooltip, and read out'); } },
		BUTTON_LINK,
		{ ...STYLE, default: 'ghost' },
		SIZE,
		COLOUR
	],
	events: [PRESS]
};

/** A published page's switch between its theme's sides, on a site drawn on both
    (docs/library/sites/publishing-basics.md#light-and-dark); on the canvas it shows the other
    side. */
const THEME_SWITCH: ComponentDesc = {
	type: 'themeswitch',
	get label() { return t('Theme Switch'); },
	icon: 'lucide:sun-moon',
	group: 'Controls',
	category: 'actions',
	get description() { return tip('A button that switches a published page between light and dark, remembered for the reader, on a site whose Side is Both'); },
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Light or dark', get description() { return tip('Shown as its tooltip, and read out'); } },
		{ ...STYLE, default: 'ghost' },
		SIZE
	]
};

/** A published page's links to its versions in the site's other languages, each by its language's
    own name (docs/library/sites/languages.md#the-language-switcher); on the canvas, the site's
    languages, linking nowhere. */
const LANGUAGE_SWITCH: ComponentDesc = {
	type: 'languageswitch',
	get label() { return t('Language Switcher'); },
	icon: 'lucide:languages',
	group: 'Controls',
	category: 'navigation',
	get description() { return tip('Links to a published page’s versions in the site’s other languages, each named in its own language; a language the page has no version in is left out'); },
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: '', get description() { return tip('Read out, naming the links; empty, Languages in the page’s language'); } },
		{ id: 'show', get name() { return t('Show'); }, type: 'enum', default: 'names', options: choices(['names', () => t('Names')], ['tags', () => t('Tags')]), get description() { return tip('Each language’s own name, Français, or its tag, FR'); } },
		{ id: 'current', get name() { return t('Current'); }, type: 'bool', default: true, get description() { return tip('Show the page’s own language too, marked, not linked'); } }
	]
};

const BUTTON_GROUP: ComponentDesc = {
	type: 'buttongroup',
	get label() { return t('Button Group'); },
	icon: 'lucide:columns-3',
	group: 'Controls',
	category: 'actions',
	get description() { return tip('Buttons side by side, each firing Press; it holds the label of the one pressed'); },
	value: 'string',
	props: [
		{ id: 'options', get name() { return t('Buttons'); }, type: 'string', default: 'Back, Next', ...OPTIONS },
		{ ...STYLE, default: 'outline' },
		SIZE,
		COLOUR,
		{ id: 'attached', get name() { return t('Joined'); }, type: 'bool', default: true, get description() { return tip('Joined into one bar, or apart'); } }
	],
	events: [PRESS]
};

const SPLIT_BUTTON: ComponentDesc = {
	type: 'splitbutton',
	get label() { return t('Split Button'); },
	icon: 'lucide:square-chevron-down',
	group: 'Controls',
	category: 'actions',
	get description() { return tip('A button with a menu of others beside it, each firing Press; it holds the label of the one pressed'); },
	value: 'string',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Run' },
		{ id: 'icon', get name() { return t('Icon'); }, type: 'string', default: '', edit: 'icon' },
		{ id: 'options', get name() { return t('Menu'); }, type: 'string', default: 'Run All, Run Again', ...OPTIONS },
		{ ...STYLE, default: 'solid' }
	],
	events: [PRESS]
};

const STEPPER: ComponentDesc = {
	type: 'stepper',
	get label() { return t('Stepper'); },
	icon: 'lucide:list-ordered',
	group: 'Controls',
	category: 'navigation',
	get description() { return tip('Steps one under another, those before the current one done; it holds the current one’s number, set by clicking a step'); },
	value: 'int',
	props: [
		{ id: 'steps', get name() { return t('Steps'); }, type: 'string', default: 'Choose, Check, Send', get description() { return tip('Separated by commas, or a list: text, or items with a Label and a Description'); } },
		{ id: 'value', get name() { return t('Starts At'); }, type: 'int', default: 1, min: 1 },
		{ id: 'numbered', get name() { return t('Numbered'); }, type: 'bool', default: false, get description() { return tip('Step 1, Step 2… over each label'); } }
	],
	events: [CHANGE]
};

const PAGINATION: ComponentDesc = {
	type: 'pagination',
	get label() { return t('Pagination'); },
	icon: 'lucide:book-open',
	group: 'Controls',
	category: 'navigation',
	get description() { return tip('Page numbers with Previous and Next; it holds the page shown'); },
	value: 'int',
	props: [
		{ id: 'pages', get name() { return t('Pages'); }, type: 'int', default: 10, min: 1 },
		{ id: 'value', get name() { return t('Starts At'); }, type: 'int', default: 1, min: 1 },
		{ id: 'round', get name() { return t('Round'); }, type: 'bool', default: false }
	],
	events: [CHANGE]
};

/** After the Button, in Actions. */
export const ACTION_CONTROLS = [ICON_BUTTON, BUTTON_GROUP, SPLIT_BUTTON, THEME_SWITCH];
/** Their own category, Navigation, last. */
export const STEP_CONTROLS = [STEPPER, PAGINATION, LANGUAGE_SWITCH];

/** What ./ActionWidget.svelte draws. */
export const ACTED = new Set(['button', 'iconbutton', 'buttongroup', 'splitbutton', 'themeswitch', 'stepper', 'pagination', 'languageswitch']);

/** Those coloured by their Colour, as a Button is, so with no Background (./layout.ts). */
export const FILLED = new Set(['button', 'iconbutton', 'buttongroup']);

/* The controls' descriptors (./components.ts): what each takes, the value it holds and the events
   it fires, in the Add menu's order. Kept apart from the layout and display components only for
   length; those that pick from options or a scale are in ./choice-controls.ts. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { ComponentDesc, EventDesc } from './components.ts';
import { CHECKBOXES, CHOICE, COUNTER, MULTISELECT, RANGE, RATING, SLIDER, TAGS } from './choice-controls.ts';
import { ACTION_CONTROLS, BUTTON_LINK, STEP_CONTROLS } from './action-controls.ts';
import { FILL_COLOURS } from './colours.ts';

const choices = (...pairs: [string, () => string][]) => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

const CHANGE: EventDesc = { id: 'change', get name() { return t('Change'); } };

/** Where a file from this computer goes, for the Image and File Fields. */
const DROP = { id: 'drop', get name() { return t('Drop Zone'); }, type: 'bool', default: true, get description() { return tip('A zone to drop a file on, or click to bring one, while none is chosen'); } };
const UPLOADS = { id: 'folder', get name() { return t('Uploads To'); }, type: 'string', default: 'Uploads', get description() { return tip('The folder in the files folder a file from this computer goes into'); } };

const FIELDS: ComponentDesc[] = [
	{
		type: 'button',
		get label() { return t('Button'); },
		icon: 'lucide:mouse-pointer-click',
		group: 'Controls',
		category: 'actions',
		get description() { return tip('Runs data sources when pressed, or goes to its Link'); },
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Run' },
			{ id: 'icon', get name() { return t('Icon'); }, type: 'string', default: 'lucide:play', edit: 'icon' },
			BUTTON_LINK,
			{ id: 'variant', get name() { return t('Style'); }, type: 'enum', default: 'solid', options: choices(['solid', () => t('Solid')], ['outline', () => t('Outline')], ['ghost', () => t('Plain')]) },
			{ id: 'size', get name() { return t('Size'); }, type: 'enum', default: 'sm', options: choices(['xs', () => t('Small')], ['sm', () => t('Normal')], ['md', () => t('Large')], ['lg', () => t('Huge')]) },
			{ id: 'colour', get name() { return t('Colour'); }, type: 'string', default: 'primary', options: FILL_COLOURS, edit: 'fill' }
		],
		events: [{ id: 'press', get name() { return t('Press'); } }]
	},
	{
		type: 'textfield',
		get label() { return t('Text Field'); },
		icon: 'lucide:text-cursor-input',
		group: 'Controls',
		category: 'text',
		get description() { return tip('A line of text to type; Change fires on Enter or leaving it'); },
		value: 'string',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Text' },
			{
				id: 'kind', get name() { return t('Kind'); }, type: 'enum', default: 'text',
				options: [{ value: 'text', get label() { return t('Text'); } }, { value: 'email', get label() { return t('Email'); } }, { value: 'url', get label() { return t('Web Address'); } }],
				get description() { return tip('What’s typed, and checked: an email or a web address gets its keyboard on a phone, and the browser’s autofill'); }
			},
			{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '' },
			{ id: 'placeholder', get name() { return t('Placeholder'); }, type: 'string', default: '' }
		],
		events: [CHANGE]
	},
	{
		type: 'textarea',
		get label() { return t('Text Area'); },
		icon: 'lucide:letter-text',
		group: 'Controls',
		category: 'text',
		get description() { return tip('Lines of text to type; Change fires on leaving it'); },
		value: 'string',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Text' },
			{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '', multiline: true },
			{ id: 'rows', get name() { return t('Rows'); }, type: 'int', default: 3 }
		],
		events: [CHANGE]
	},
	{
		type: 'number',
		get label() { return t('Number Field'); },
		icon: 'lucide:hash',
		group: 'Controls',
		category: 'number',
		get description() { return tip('A number to type or drag'); },
		value: 'float',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Number' },
			{ id: 'value', get name() { return t('Starts At'); }, type: 'float', default: 0 },
			{ id: 'min', get name() { return t('Min'); }, type: 'string', default: '', get description() { return tip('Empty for none'); } },
			{ id: 'max', get name() { return t('Max'); }, type: 'string', default: '', get description() { return tip('Empty for none'); } },
			{ id: 'integer', get name() { return t('Whole Numbers'); }, type: 'bool', default: false }
		],
		events: [CHANGE]
	},
	{
		type: 'switch',
		get label() { return t('Switch'); },
		icon: 'lucide:toggle-right',
		group: 'Controls',
		category: 'choice',
		get description() { return tip('On or off'); },
		value: 'bool',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Switch' },
			{ id: 'value', get name() { return t('Starts On'); }, type: 'bool', default: false }
		],
		events: [CHANGE]
	},
	{
		type: 'select',
		get label() { return t('Select'); },
		icon: 'lucide:chevrons-up-down',
		group: 'Controls',
		category: 'choice',
		get description() { return tip('One of a list of options'); },
		value: 'string',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Choice' },
			{ id: 'options', get name() { return t('Options'); }, type: 'string', default: 'One, Two, Three', get description() { return tip('Separated by commas, or a list'); } },
			{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '' }
		],
		events: [CHANGE]
	},
	{
		type: 'date',
		get label() { return t('Date'); },
		icon: 'lucide:calendar',
		group: 'Controls',
		category: 'datetime',
		get description() { return tip('A day, as YYYY-MM-DD'); },
		value: 'string',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Date' },
			{ id: 'value', get name() { return t('Starts On'); }, type: 'string', default: '', get description() { return tip('YYYY-MM-DD; empty for none'); } }
		],
		events: [CHANGE]
	},
	{
		type: 'imagefield',
		get label() { return t('Image Field'); },
		icon: 'lucide:image-plus',
		group: 'Controls',
		category: 'files',
		get description() { return tip('A picture to choose or bring from this computer; it holds its path'); },
		value: 'string',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Picture' },
			{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '', subtype: 'file_path' },
			UPLOADS,
			DROP
		],
		events: [CHANGE]
	},
	{
		type: 'filefield',
		get label() { return t('File Field'); },
		icon: 'lucide:file-plus',
		group: 'Controls',
		category: 'files',
		get description() { return tip('A file to choose or bring from this computer; it holds its path'); },
		value: 'string',
		props: [
			{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'File' },
			{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '', subtype: 'file_path' },
			UPLOADS,
			DROP
		],
		events: [CHANGE]
	}
];

const TIME: ComponentDesc = {
	type: 'time',
	get label() { return t('Time'); },
	icon: 'lucide:clock',
	group: 'Controls',
	category: 'datetime',
	get description() { return tip('A time of day, as HH:MM, typed or picked'); },
	value: 'string',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Time' },
		{ id: 'value', get name() { return t('Starts At'); }, type: 'string', default: '', get description() { return tip('HH:MM; empty for none'); } },
		{ id: 'step', get name() { return t('Minutes Step'); }, type: 'int', default: 5, min: 1, get description() { return tip('Between the minutes listed'); } }
	],
	events: [CHANGE]
};

/** A month of days to pick one on, as Date's picker shows it, some marked with a dot. */
const CALENDAR: ComponentDesc = {
	type: 'calendar',
	get label() { return t('Calendar Month'); },
	icon: 'lucide:calendar-days',
	group: 'Controls',
	category: 'datetime',
	get description() { return tip('A month to pick a day on, as YYYY-MM-DD, with days marked: a list’s dates'); },
	value: 'string',
	props: [
		{ id: 'value', get name() { return t('Starts On'); }, type: 'string', default: '', get description() { return tip('YYYY-MM-DD, the month shown first; empty for none, showing this month'); } },
		{ id: 'marked', get name() { return t('Marked Days'); }, type: 'json', default: [], get description() { return tip('A list of days as YYYY-MM-DD, or items with a Date field, each marked with a dot'); } }
	],
	events: [CHANGE]
};

/** No Starts With: a password isn't kept in the widget. */
const PASSWORD: ComponentDesc = {
	type: 'password',
	get label() { return t('Password'); },
	icon: 'lucide:key-round',
	group: 'Controls',
	category: 'text',
	get description() { return tip('A password, hidden as it’s typed and kept out of the run’s record and the log; Change fires on Enter or leaving it'); },
	value: 'string',
	secret: true,
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Password' },
		{ id: 'placeholder', get name() { return t('Placeholder'); }, type: 'string', default: '' }
	],
	events: [CHANGE]
};

const CODE: ComponentDesc = {
	type: 'code',
	get label() { return t('Code'); },
	icon: 'lucide:rectangle-ellipsis',
	group: 'Controls',
	category: 'text',
	get description() { return tip('A one-time code, a box per character; Change fires once it’s filled'); },
	value: 'string',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Code' },
		{ id: 'length', get name() { return t('Length'); }, type: 'int', default: 6, min: 2 },
		{ id: 'kind', get name() { return t('Characters'); }, type: 'enum', default: 'numeric', options: choices(['numeric', () => t('Digits')], ['alphanumeric', () => t('Letters and Digits')]) },
		{ id: 'masked', get name() { return t('Hidden'); }, type: 'bool', default: false, get description() { return tip('Shown as dots, as a password is'); } }
	],
	events: [CHANGE]
};

const PHONE: ComponentDesc = {
	type: 'phone',
	get label() { return t('Phone'); },
	icon: 'lucide:phone',
	group: 'Controls',
	category: 'text',
	get description() { return tip('A phone number with its country’s code; it holds the whole number, as +15551234567'); },
	value: 'string',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Phone' },
		{ id: 'country', get name() { return t('Country'); }, type: 'string', default: 'CA', get description() { return tip('Where its code is from at first, as a two-letter code: CA, GB, US'); } },
		{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '' }
	],
	events: [CHANGE]
};

/** A search's words, sent as typing settles, as a list's search is. */
const SEARCH: ComponentDesc = {
	type: 'search',
	get label() { return t('Search'); },
	icon: 'lucide:search',
	group: 'Controls',
	category: 'text',
	get description() { return tip('Words to search for; Change fires once typing settles, or on Enter'); },
	value: 'string',
	props: [
		{ id: 'placeholder', get name() { return t('Placeholder'); }, type: 'string', default: 'Search' },
		{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '' }
	],
	events: [CHANGE]
};

const COLOUR: ComponentDesc = {
	type: 'colour',
	get label() { return t('Colour'); },
	icon: 'lucide:palette',
	group: 'Controls',
	category: 'choice',
	get description() { return tip('A colour, picked or typed, as #rrggbb'); },
	value: 'string',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Colour' },
		{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '#3B82F6', get description() { return tip('#rrggbb, or with its alpha'); } }
	],
	events: [CHANGE]
};

const by = Object.fromEntries(FIELDS.map((c) => [c.type, c]));

/** A Text Field's kinds, each an input's type: the keyboard a phone shows, and the browser's autofill. */
export const TEXT_KINDS = new Set(['text', 'email', 'url']);

export const CONTROLS: ComponentDesc[] = [
	by.button,
	...ACTION_CONTROLS,
	by.textfield,
	by.textarea,
	PASSWORD,
	CODE,
	PHONE,
	SEARCH,
	by.number,
	COUNTER,
	SLIDER,
	RANGE,
	RATING,
	by.switch,
	COLOUR,
	CHECKBOXES,
	CHOICE,
	by.select,
	MULTISELECT,
	TAGS,
	by.date,
	TIME,
	CALENDAR,
	by.imagefield,
	by.filefield,
	...STEP_CONTROLS
];

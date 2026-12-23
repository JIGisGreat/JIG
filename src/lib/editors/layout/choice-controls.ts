/* The controls that pick from options or a scale (./controls.ts): numbers by slider, counter and
   stars, and choices from a list. Kept apart from the fields only for length. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { ComponentDesc, EventDesc, PropDesc } from './components.ts';
import { keeping } from './layout.ts';
import { listOf } from './values.ts';

const choices = (...pairs: [string, () => string][]) => pairs.map(([value, label]) => ({ value, get label() { return label(); } }));

const CHANGE: EventDesc = { id: 'change', get name() { return t('Change'); } };

const OPTIONS = { id: 'options', get name() { return t('Options'); }, type: 'string', default: 'One, Two, Three', get description() { return tip('Separated by commas, or a list of text or of items with a Value and a Label or Name'); } };
const LAYOUT: PropDesc = { id: 'direction', get name() { return t('Layout'); }, type: 'enum', default: 'vertical', options: choices(['vertical', () => t('Down')], ['horizontal', () => t('Across')]) };
const MIN = { id: 'min', get name() { return t('Min'); }, type: 'float', default: 0 };
const MAX = { id: 'max', get name() { return t('Max'); }, type: 'float', default: 100 };
const STEP = { id: 'step', get name() { return t('Step'); }, type: 'float', default: 1, get description() { return tip('What a move changes it by'); } };
const UNIT = { id: 'unit', get name() { return t('Unit'); }, type: 'string', default: '', get description() { return tip('Shown after the value: “%”, “ °C”'); } };
const SHOW = { id: 'show', get name() { return t('Show Value'); }, type: 'bool', default: true };

/** Text from the list a value holds, each as text. */
const texts = (v: unknown) => listOf(v).map((x) => String(x));

export const SLIDER: ComponentDesc = {
	type: 'slider',
	get label() { return t('Slider'); },
	icon: 'lucide:sliders-horizontal',
	group: 'Controls',
	category: 'number',
	get description() { return tip('A number between a min and a max, dragged; Change fires once it settles'); },
	value: 'float',
	props: [{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Amount' }, { id: 'value', get name() { return t('Starts At'); }, type: 'float', default: 50 }, MIN, MAX, STEP, UNIT, SHOW],
	events: [CHANGE]
};

export const RANGE: ComponentDesc = {
	type: 'range',
	get label() { return t('Range'); },
	icon: 'lucide:move-horizontal',
	group: 'Controls',
	category: 'number',
	get description() { return tip('A low and a high number between a min and a max; it holds both, as a list'); },
	value: 'json',
	start: (v) => {
		const [low = 0, high = low] = texts(v).map(Number).filter(Number.isFinite);
		return [Math.min(low, high), Math.max(low, high)];
	},
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Range' },
		{ id: 'value', get name() { return t('Starts At'); }, type: 'string', default: '25, 75', get description() { return tip('The low and the high, separated by a comma'); } },
		MIN, MAX, STEP, UNIT, SHOW
	],
	events: [CHANGE]
};

export const COUNTER: ComponentDesc = {
	type: 'counter',
	get label() { return t('Counter'); },
	icon: 'lucide:square-plus',
	group: 'Controls',
	category: 'number',
	get description() { return tip('A whole number to type, or step with − and +'); },
	value: 'int',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Count' },
		{ id: 'value', get name() { return t('Starts At'); }, type: 'int', default: 0 },
		{ id: 'min', get name() { return t('Min'); }, type: 'string', default: '', get description() { return tip('Empty for none'); } },
		{ id: 'max', get name() { return t('Max'); }, type: 'string', default: '', get description() { return tip('Empty for none'); } }
	],
	events: [CHANGE]
};

export const RATING: ComponentDesc = {
	type: 'rating',
	get label() { return t('Rating'); },
	icon: 'lucide:star',
	group: 'Controls',
	category: 'number',
	get description() { return tip('Stars out of a number; it holds how many are chosen'); },
	value: 'int',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Rating' },
		{ id: 'value', get name() { return t('Starts At'); }, type: 'int', default: 0, min: 0 },
		{ id: 'max', get name() { return t('Stars'); }, type: 'int', default: 5, min: 1 }
	],
	events: [CHANGE]
};

export const CHECKBOXES: ComponentDesc = {
	type: 'checkboxes',
	get label() { return t('Checkboxes'); },
	icon: 'lucide:list-checks',
	group: 'Controls',
	category: 'choice',
	get description() { return tip('Any of a list of options, each with a box; it holds those checked, as a list'); },
	value: 'json',
	start: texts,
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Options' },
		OPTIONS,
		{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '', get description() { return tip('Those checked, separated by commas'); } },
		LAYOUT
	],
	events: [CHANGE]
};

export const CHOICE: ComponentDesc = {
	type: 'choice',
	get label() { return t('Choice'); },
	icon: 'lucide:circle-dot',
	group: 'Controls',
	category: 'choice',
	get description() { return tip('One of a few options, all in view: radio buttons or segments'); },
	value: 'string',
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Choice' },
		OPTIONS,
		{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '' },
		{ id: 'style', get name() { return t('Style'); }, type: 'enum', default: 'radio', options: choices(['radio', () => t('Radio Buttons')], ['segments', () => t('Segments')]) },
		keeping(LAYOUT, { when: { prop: 'style', is: 'radio' } }),
		{ id: 'segments_direction', get name() { return t('Layout'); }, type: 'enum', default: 'horizontal', options: choices(['horizontal', () => t('Across')], ['vertical', () => t('Down')]), when: { prop: 'style', is: 'segments' } }
	],
	events: [CHANGE]
};

export const MULTISELECT: ComponentDesc = {
	type: 'multiselect',
	get label() { return t('Multi Select'); },
	icon: 'lucide:list-plus',
	group: 'Controls',
	category: 'choice',
	get description() { return tip('Any of a list of options, from a dropdown; it holds those chosen, as a list'); },
	value: 'json',
	start: texts,
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Choices' },
		OPTIONS,
		{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '', get description() { return tip('Those chosen, separated by commas'); } },
		{ id: 'placeholder', get name() { return t('Placeholder'); }, type: 'string', default: 'Choose…' },
		{ id: 'max', get name() { return t('At Most'); }, type: 'int', default: 0, min: 0, get description() { return tip('How many can be chosen; 0 for any'); } }
	],
	events: [CHANGE]
};

export const TAGS: ComponentDesc = {
	type: 'tags',
	get label() { return t('Tags'); },
	icon: 'lucide:tags',
	group: 'Controls',
	category: 'choice',
	get description() { return tip('Words typed as tags, each added with Enter or a comma; it holds them, as a list'); },
	value: 'json',
	start: texts,
	props: [
		{ id: 'label', get name() { return t('Label'); }, type: 'string', default: 'Tags' },
		{ id: 'value', get name() { return t('Starts With'); }, type: 'string', default: '', get description() { return tip('Separated by commas'); } },
		{ id: 'placeholder', get name() { return t('Placeholder'); }, type: 'string', default: '' }
	],
	events: [CHANGE]
};

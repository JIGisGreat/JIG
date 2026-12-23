/* The icon picker's tabs (IconPicker.svelte): Lucide by its own categories, which
   `scripts/icon-categories.mjs` keeps in `icon-categories.json`, its icons in none of them under
   Other, then Stash, which has no categories, whole. Loaded the first time a picker opens. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { iconNames } from './Icon.svelte';

export interface IconTab {
	value: string;
	label: string;
	icons: string[];
}

/** Lucide's categories' titles, in the language shown. A category Lucide adds later is its id with
    a capital until it's added here. */
const TITLES: Record<string, () => string> = {
	accessibility: () => t('Accessibility'),
	account: () => t('Account'),
	animals: () => t('Animals'),
	arrows: () => t('Arrows'),
	buildings: () => t('Buildings'),
	charts: () => t('Charts'),
	communication: () => t('Communication'),
	connectivity: () => t('Connectivity'),
	cursors: () => t('Cursors'),
	design: () => t('Design'),
	development: () => t('Development'),
	devices: () => t('Devices'),
	emoji: () => t('Emoji'),
	files: () => t('Files'),
	finance: () => t('Finance'),
	'food-beverage': () => t('Food & Drink'),
	gaming: () => t('Gaming'),
	home: () => t('Home'),
	layout: () => t('Layout'),
	'letters-digits': () => t('Letters & Digits'),
	mail: () => t('Mail'),
	math: () => t('Math'),
	medical: () => t('Medical'),
	multimedia: () => t('Multimedia'),
	nature: () => t('Nature'),
	navigation: () => t('Navigation'),
	notifications: () => t('Notifications'),
	people: () => t('People'),
	photography: () => t('Photography'),
	science: () => t('Science'),
	seasons: () => t('Seasons'),
	security: () => t('Security'),
	shapes: () => t('Shapes'),
	shopping: () => t('Shopping'),
	social: () => t('Social'),
	sports: () => t('Sports'),
	sustainability: () => t('Sustainability'),
	text: () => t('Text'),
	time: () => t('Time'),
	tools: () => t('Tools'),
	transportation: () => t('Transportation'),
	travel: () => t('Travel'),
	weather: () => t('Weather'),
};

const title = (id: string) => TITLES[id]?.() ?? id[0].toUpperCase() + id.slice(1).replace(/-/g, ' ');

let loading: Promise<IconTab[]> | null = null;

/** Every tab after the picker's own suggestions, loaded once. */
export function iconTabs(): Promise<IconTab[]> {
	loading ??= import('./icon-categories.json').then(({ default: categories }) => {
		const byCategory = categories as Record<string, string[]>;
		const placed = new Set<string>();
		const tabs: IconTab[] = Object.entries(byCategory).map(([id, names]) => {
			const icons = names.map((n) => `lucide:${n}`);
			for (const i of icons) placed.add(i);
			return { value: `lucide/${id}`, get label() { return title(id); }, icons };
		});
		tabs.push({ value: 'lucide/other', get label() { return t('Other'); }, icons: iconNames('lucide').filter((i) => !placed.has(i)) });
		tabs.push({ value: 'stash', label: 'Stash', icons: iconNames('stash') });
		return tabs;
	});
	return loading;
}

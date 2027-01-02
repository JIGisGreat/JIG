/* The text components (docs/editors/layout-editor/components/text.md#text-and-headings): Text, Heading and Markdown,
   their descriptors (./components.ts), first in Display's menu. A Text's type is its own, a
   Heading's the theme's heading styles and a Markdown's the theme's body text, each with the same
   overrides (./text.ts). Drawn by ./TextWidget.svelte. Kept apart from ./components.ts for
   length. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { TEXT_COLOURS } from './colours.ts';
import type { Choice, ComponentDesc } from './components.ts';
import { ALIGN_CHOICES, TEXT_PROPS, themedText, VERTICAL_ALIGN } from './text.ts';

/** A Heading's levels, 1 to 6: its `<h1>` to `<h6>`. */
const LEVELS: Choice[] = [1, 2, 3, 4, 5, 6].map((n) => ({ value: String(n), get label() { return t('Level {n}', { n }); } }));

/** A Heading's level as a number, 1 to 6; 2 for what isn't one (a bound value can be anything). */
export function levelOf(v: unknown): number {
	const n = Math.round(Number(v));
	return Number.isFinite(n) ? Math.min(6, Math.max(1, n)) : 2;
}

export const TEXT_COMPONENTS: ComponentDesc[] = [
	{
		type: 'text',
		get label() { return t('Text'); },
		icon: 'lucide:type',
		group: 'Display',
		category: 'text',
		get description() { return tip('A line or paragraph of text'); },
		props: [
			{ id: 'text', get name() { return t('Text'); }, type: 'string', default: 'Text', multiline: true },
			...TEXT_PROPS,
			{ id: 'tone', get name() { return t('Colour'); }, type: 'string', default: 'primary', options: TEXT_COLOURS, edit: 'colour' },
			{ id: 'align', get name() { return t('Align'); }, type: 'enum', default: 'left', options: ALIGN_CHOICES },
			VERTICAL_ALIGN
		]
	},
	{
		type: 'heading',
		get label() { return t('Heading'); },
		icon: 'lucide:heading',
		group: 'Display',
		category: 'text',
		get description() { return tip('A title, level 1 to 6, in the theme’s heading styles: one Level 1 per page reads best'); },
		props: [
			{ id: 'text', get name() { return t('Text'); }, type: 'string', default: 'Heading' },
			{
				id: 'level', get name() { return t('Level'); }, type: 'enum', default: '2', options: LEVELS,
				get description() { return tip('1 is the page’s title, 2 a section’s, and so on down to 6: what a screen reader and a search engine read as its outline'); }
			},
			...themedText(TEXT_COLOURS)
		]
	},
	{
		type: 'markdown',
		get label() { return t('Markdown'); },
		icon: 'lucide:file-text',
		group: 'Display',
		category: 'text',
		get description() { return tip('Markdown, as chat replies show it'); },
		props: [{ id: 'text', get name() { return t('Text'); }, type: 'string', default: '**Markdown**', multiline: true }, ...themedText(TEXT_COLOURS)]
	}
];

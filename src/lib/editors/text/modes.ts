/* Markdown's modes (docs/editors/text-editor/editing.md#markdowns-modes), as Obsidian's: Source,
   Live Preview and Reading, the area's `markdown` view option, following Preferences until the area
   picks one. Ctrl+E goes between Reading and the editing mode the area was in last. A Fountain
   script has the same three (docs/editors/text-editor/fountain.md). */

import { isMarkdown, languageOf } from '#lib/components/CodeEditor.svelte';
import { setView, viewFor } from '#lib/app/interface.svelte.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { TextSpace } from './texts.svelte.ts';

export type MarkdownMode = 'source' | 'live' | 'reading';

const MODES: MarkdownMode[] = ['source', 'live', 'reading'];

/** Whether a text is a Fountain script. */
export const isFountain = (name: string | null | undefined) => /\.fountain$/i.test(name ?? '');

/** The modes a text can be shown in: Markdown's three and a Fountain script's, none for others. */
export function modesOf(name: string | null | undefined): MarkdownMode[] {
	return isMarkdown(languageOf(name)) || isFountain(name) ? MODES : [];
}

/** The mode a text is shown in, in this area: Live Preview where the area's isn't one it has. */
export function shownMode(area: AreaLeaf, name: string | null | undefined): MarkdownMode {
	const modes = modesOf(name);
	if (!modes.length) return 'source';
	const mode = modeOf(area);
	return modes.includes(mode) ? mode : 'live';
}

/** The area's mode for a Markdown text. */
export function modeOf(area: AreaLeaf): MarkdownMode {
	const mode = viewFor(area).markdown;
	return MODES.includes(mode as MarkdownMode) ? (mode as MarkdownMode) : 'live';
}

export function setMode(area: AreaLeaf, space: TextSpace, mode: MarkdownMode): void {
	if (mode !== 'reading') space.editing = mode;
	else {
		const was = modeOf(area);
		if (was !== 'reading') space.editing = was;
	}
	setView(area, 'markdown', mode);
}

/** Ctrl+E: Reading, or back to editing as the area was. */
export function toggleReading(area: AreaLeaf, space: TextSpace): void {
	setMode(area, space, modeOf(area) === 'reading' ? (space.editing ?? 'live') : 'reading');
}

/** Each mode's name, icon and what it does, for View and the header. */
export const modeChoices = (): { value: MarkdownMode; label: string; icon: string; description: string }[] => [
	{ value: 'source', label: t('Source'), icon: 'lucide:code', description: tip('The text as it is, highlighted') },
	{ value: 'live', label: t('Live Preview'), icon: 'lucide:pencil-line', description: tip('Formatting shown as you edit, its marks where the cursor is') },
	{ value: 'reading', label: t('Reading'), icon: 'lucide:book-open', description: tip('Formatted to read, not edited ({key})', { key: t('Ctrl+E', null, 'key') }) }
];

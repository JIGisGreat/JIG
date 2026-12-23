/* The Text Editor's browser (docs/editors/text-editor/editing.md#layout), a data-block selector's
   mega menu (`BrowserMenu`): New Text, then the open texts, Recent the last opened first, All by
   name. */

import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { byName, RECENT, savedAt } from '#lib/app/browser-entries.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { newText, texts, type Text } from './texts.svelte.ts';

/** `shown` is the key of the text shown; `save` and `close` are a text's right-click. */
export function textBrowser(shown: string | null, show: (txt: Text) => void, save: (txt: Text) => void, close: (txt: Text) => void): BrowserMenu {
	const entry = (txt: Text): BrowserEntry => ({
		id: txt.key,
		label: txt.name,
		icon: 'lucide:file-text',
		hint: txt.dirty ? '●' : undefined,
		description: txt.path ?? t('Not saved yet'),
		checked: txt.key === shown,
		saved: savedAt(txt.info?.modified),
		onclick: () => show(txt),
		// Texts are files: closing is what takes one off the list.
		context: () => [
			{ id: 'save', label: t('Save'), icon: 'lucide:save', disabled: !txt.path || !txt.dirty, onclick: () => save(txt) },
			{ id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, onclick: () => close(txt) }
		]
	});
	const open = texts.open.map(entry);
	return {
		create: [{ id: 'new', label: t('New Text'), icon: 'lucide:file-plus', keys: t('Alt+N', null, 'key'), description: tip('An empty text, saved where you choose'), onclick: () => show(newText()) }],
		recent: open.slice(-RECENT).reverse(),
		all: byName(open),
		empty: t('No open texts')
	};
}

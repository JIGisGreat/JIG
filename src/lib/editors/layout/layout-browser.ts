/* The Layout Editor's browser (docs/editors/layout-editor/the-editor.md#making-a-layout), a
   data-block selector's mega menu (`BrowserMenu`): the four New items; Recent, the last saved; All
   by name; Widgets, Layouts, Pages, Web Templates and Document Templates; and Assets. Each shows
   its type's icon, or its own. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { findDraft } from '#lib/app/drafts.svelte.ts';
import { RECENT, savedAt } from '#lib/app/browser-entries.ts';
import { cataloguePath } from '#lib/editors/assets/library.svelte.ts';
import { locale, t } from '#lib/i18n/i18n.svelte.ts';
import { layoutIcon, typeIcon, type LayoutInfo } from './layouts.svelte.ts';

/** `shown` is the key of the one shown; `context` a layout's right-click; `create` the New items. */
export function layoutBrowser(list: LayoutInfo[], shown: string | null | undefined, show: (key: string) => void, context: (w: LayoutInfo) => MenuButtonItem[], create: MenuButtonItem[]): BrowserMenu {
	// One collator for the sort: making one per comparison is slow with hundreds.
	const order = new Intl.Collator(locale(), { numeric: true });
	const entry = (w: LayoutInfo): BrowserEntry => {
		return {
			id: w.id,
			label: w.name,
			icon: layoutIcon(w),
			hint: findDraft(w.key)?.dirty ? t('unsaved') : undefined,
			description: w.description || undefined,
			checked: w.key === shown,
			kind: w.type,
			catalogue: cataloguePath(w.catalogue),
			saved: savedAt(w.updated),
			onclick: () => show(w.key),
			context: () => context(w)
		};
	};
	const all = list.map(entry).sort((a, b) => order.compare(a.label, b.label));
	const byId = new Map(all.map((e) => [e.id, e]));
	const recent = [...list].sort((a, b) => (a.updated < b.updated ? 1 : a.updated > b.updated ? -1 : 0)).slice(0, RECENT).map((w) => byId.get(w.id)!);
	return {
		create,
		recent,
		all,
		kinds: [
			{ id: 'widget', label: t('Widgets'), name: t('Widget'), icon: typeIcon('widget') },
			{ id: 'layout', label: t('Layouts'), name: t('Layout'), icon: typeIcon('layout') },
			{ id: 'page', label: t('Pages'), name: t('Page'), icon: typeIcon('page') },
			{ id: 'web_template', label: t('Web Templates'), name: t('Web Template'), icon: typeIcon('web_template') },
			{ id: 'page_template', label: t('Document Templates'), name: t('Document Template'), icon: typeIcon('page_template') }
		],
		assets: list.filter((w) => w.asset).map((w) => byId.get(w.id)!)
	};
}

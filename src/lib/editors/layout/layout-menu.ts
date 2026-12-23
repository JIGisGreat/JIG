/* A layout's right-click items, as the Layout Editor's browser offers them and the Widget
   area's does too (docs/editors/layout-editor/README.md): Duplicate, Render… (a layout of
   fixed-size pages, ./render-layout.ts), Mark as Asset, Delete; none on
   a wall display, which shows widgets but doesn't change them
   (docs/editors/dashboard/wall-display.md#editors-on-a-wall). */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { assetItems, resourceTarget } from '#lib/editors/assets/asset-target.ts';
import { layoutResource } from '#lib/editors/assets/resources.svelte.ts';
import { deleteUsed } from '../sites/site-uses.ts';
import { askRender } from './render-layout.ts';
import { deleteLayout, duplicateLayout, findLayout, showLayout, type LayoutInfo } from './layouts.svelte.ts';

/** A layout's items. The offering editor shows the copy (`duplicated`) and stops showing one
    that's deleted (`deleted`). */
export function layoutItems(w: LayoutInfo | undefined, on: { duplicated: (made: LayoutInfo) => void; deleted: (w: LayoutInfo) => void }): MenuButtonItem[] {
	if (onWall()) return [];
	return [
		{
			id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', disabled: !w,
			onclick: async () => {
				const made = w && (await duplicateLayout(w));
				if (made) on.duplicated(made);
			}
		},
		// Only a layout of fixed-size pages is rendered.
		...(w?.page ? [{
			id: 'render', label: t('Render…'), icon: 'lucide:printer',
			description: tip('Its pages, as saved, to a PDF or a PNG of each'), onclick: () => askRender(w)
		}] : []),
		...assetItems(w && resourceTarget(layoutResource(w)), { separator: true }),
		{
			id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: !w, description: tip('Undo brings it back'),
			onclick: async () => {
				if (w && (await deleteUsed([w.key], w.name, t('Delete Layout'), (first) => deleteLayout(w, undefined, first)))) on.deleted(w);
			}
		}
	];
}

/** Open in Layout Editor for a widget shown inside another, or in a chat: off while it's gone. */
export const openLayoutItem = (key: string): MenuButtonItem => ({
	id: 'open', label: t('Open in Layout Editor'), icon: 'lucide:external-link', separator: true, disabled: !findLayout(key), onclick: () => void showLayout(key)
});

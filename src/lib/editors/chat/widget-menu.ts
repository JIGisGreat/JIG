/* A message's widget's right-click and corner menu (docs/editors/chat/widgets.md#keeping-one): Keep
   as Widget makes one an agent made for the chat a layout of the user's, an undo step; Mark as
   Asset and Open in Layout Editor follow from there, keeping it first. A saved widget opens. A
   wall display offers none of them (docs/editors/dashboard/wall-display.md#editors-on-a-wall). */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { engineCall } from '#lib/app/engine.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { assetItems, resourceTarget } from '#lib/editors/assets/asset-target.ts';
import { layoutResource, markAsset } from '#lib/editors/assets/resources.svelte.ts';
import { openLayoutItem } from '#lib/editors/layout/layout-menu.ts';
import { findLayout, madeLayout, put, showLayout, type LayoutInfo } from '#lib/editors/layout/layouts.svelte.ts';
import type { ChatWidget } from './types.ts';

/** The layout a chat-only widget was kept as, while it's there. */
export const keptAs = (item: ChatWidget): LayoutInfo | undefined => (item.kept ? findLayout(item.kept) : undefined);

/** Keep as Widget: the layout made, an undo step, or the one it was kept as already, which the
    engine gives again while the layouts aren't loaded yet, and is no step. */
export async function keepWidget(chat: string, message: string, item: ChatWidget): Promise<LayoutInfo | null> {
	const had = keptAs(item);
	if (had) return had;
	if (onWall()) return null;
	const path = `/api/chats/${encodeURIComponent(chat)}/messages/${encodeURIComponent(message)}/widgets/${encodeURIComponent(item.id)}/keep`;
	const got = await engineCall<LayoutInfo & { made: boolean }>('POST', path);
	if (!got) return null;
	const { made, ...w } = got;
	item.kept = w.key;
	if (made) madeLayout(w, t('Keep as Widget'));
	else put(w);
	return w;
}

export function chatWidgetItems(chat: string, message: string, item: ChatWidget): MenuButtonItem[] {
	if (onWall()) return [];
	if (item.widget) return [openLayoutItem(item.widget)];
	const kept = keptAs(item);
	if (kept) {
		return [
			{ id: 'keep', label: t('Keep as Widget'), icon: 'lucide:save', disabled: true, description: tip('Kept as “{name}”', { name: kept.name }) },
			...assetItems(resourceTarget(layoutResource(kept)), { separator: true }),
			openLayoutItem(kept.key)
		];
	}
	const keep = () => keepWidget(chat, message, item);
	return [
		{ id: 'keep', label: t('Keep as Widget'), icon: 'lucide:save', description: tip('Make it one of your widgets; the chat still shows it as the agent made it'), onclick: () => void keep() },
		{
			id: 'mark-asset', label: t('Mark as Asset'), icon: 'lucide:bookmark-plus', separator: true, description: tip('Keep it as a widget and offer it in every dashboard’s Add menu'),
			onclick: async () => {
				const w = await keep();
				if (w) await markAsset(layoutResource(w));
			}
		},
		{
			id: 'open', label: t('Open in Layout Editor'), icon: 'lucide:external-link', separator: true, description: tip('Keeps it as a widget first'),
			onclick: async () => {
				const w = await keep();
				if (w) await showLayout(w.key);
			}
		}
	];
}

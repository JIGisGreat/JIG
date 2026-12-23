/* The Chat editor's browser of chats (docs/editors/chat/chat-editor.md), a data-block selector's
   mega menu (`BrowserMenu`) laid out as the Chats list is: New Chat and New Temporary Chat; Recent,
   the last used, newest first; Pinned; and All, pinned chats then the rest under Today, Yesterday,
   Previous 7 Days, Previous 30 Days and the months, as the list's Recent has them. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { RECENT, savedAt } from '#lib/app/browser-entries.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { period } from './chat-list.svelte.ts';
import type { ChatSummary } from './types.ts';

/** `chats` newest first, as the engine lists them; `start` starts a new one, temporary or not. */
export function chatBrowser(chats: ChatSummary[], shown: string | null | undefined, show: (id: string) => void, context: (c: ChatSummary) => MenuButtonItem[], start: (temporary: boolean) => void): BrowserMenu {
	const entry = (c: ChatSummary): BrowserEntry => ({
		id: c.id,
		label: c.title || t('New chat'),
		icon: c.pinned ? 'lucide:pin' : 'lucide:message-square',
		hint: c.agent_name ?? undefined,
		checked: c.id === shown,
		group: c.pinned ? t('Pinned') : period(c.updated),
		saved: savedAt(c.updated),
		onclick: () => show(c.id),
		context: () => context(c)
	});
	const entries = chats.map(entry);
	const pinned = entries.filter((_, i) => chats[i].pinned);
	return {
		create: [
			{ id: 'new', label: t('New Chat'), icon: 'lucide:message-square-plus', description: tip('A chat with the agent of the one shown'), onclick: () => start(false) },
			{ id: 'new-temp', label: t('New Temporary Chat'), icon: 'lucide:message-square-dashed', description: tip('Not listed, and deleted when you leave it'), onclick: () => start(true) }
		],
		recent: entries.slice(0, RECENT),
		lists: [{ id: 'pinned', label: t('Pinned'), icon: 'lucide:pin', entries: pinned }],
		all: [...pinned, ...entries.filter((_, i) => !chats[i].pinned)],
		empty: t('No chats yet')
	};
}

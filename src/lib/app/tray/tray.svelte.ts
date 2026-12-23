/* The tray's notifications (docs/editors/window/tray.md): new mail, reminders, tasks due,
   chats' replies, SSH keys due to be rotated and workflows' own (Notify), as the engine lists them
   (`operations/notifications.py`), which keeps what's been seen and dismissed for every window.
   New mail, a task or key coming due and a workflow's get a toast under the tray here, as does a
   workflow's toast alone (a `notify` event, docs/architecture/operations/window.md#notify);
   reminders and replies get theirs where they're heard (`reminders.svelte.ts`,
   `outcomes.svelte.ts`). Each toasted here makes its sound too (`sounds/`), mail *receive* and the
   rest *notification*, or the one a workflow's Notify names in its place. An account's Inbox or a
   chat on screen in the workspace in front sees its notification. Imported once by the window. */

import { untrack } from 'svelte';
import { CLIENT_ID, engineCall, onDataChange, onWindowEvent, type Reminder } from '#lib/app/engine.svelte.ts';
import { interfacePrefs } from '#lib/app/interface.svelte.ts';
import { areasOnScreen } from '#lib/app/phone/phone.svelte.ts';
import { systemNotify } from '#lib/app/notifications.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import type { Notice } from '#lib/app/openers.ts';
import { goTo } from '#lib/app/outcomes.svelte.ts';
import { show } from '#lib/app/show.ts';
import { playEvent } from '#lib/app/sounds/player.ts';
import { noticeSound } from '#lib/app/sounds/prefs.ts';
import { locale, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { dateTimeOf, dueIsPast } from '../time-of-day.ts';
import { timeOfDay } from '../when.ts';
import { toast, toastView } from '#lib/state/toast.svelte.ts';

interface Common {
	id: string;
	/** When it came, in seconds since the epoch. */
	at: number;
}

export type TrayNotice = Common &
	(
		| { kind: 'mail'; account: string; name: string; folder: string; count: number; from: string; subject: string }
		| ({ kind: 'reminder' } & Reminder)
		| { kind: 'task'; task: string; list: string; list_name: string; title: string; due: string; overdue: boolean }
		| { kind: 'chat'; chat: string; title: string; agent: string; count: number }
		| { kind: 'ssh_key'; key: string; name: string; due: string }
		| ({ kind: 'notice' } & Notice)
	);

export const tray = $state<{ list: TrayNotice[]; open: boolean }>({ list: [], open: false });

export const TRAY_ICONS: Record<TrayNotice['kind'], string> = {
	mail: 'lucide:mail',
	reminder: 'lucide:calendar-clock',
	task: 'lucide:circle-check',
	chat: 'lucide:message-circle',
	ssh_key: 'lucide:key-round',
	notice: 'lucide:bell'
};

/** A notification's icon: its kind's, or the one a workflow gave. */
export const noticeIcon = (n: TrayNotice): string => (n.kind === 'notice' && n.icon) || TRAY_ICONS[n.kind];

/** What a workflow's notification says: an automation's Show offered, or its own words. */
function toldText(n: Notice): { title: string; detail: string } {
	if (n.wants && n.show) return { title: rpt('{who} wants to show “{name}”', { who: n.wants, name: n.show.name }), detail: '' };
	// A run's is headed with who told, so what an agent or a workflow says can't pass for JIG's
	// own (docs/editors/window/tray.md#the-notifications).
	if (n.from) return { title: rpt('{who}: {title}', { who: n.from, title: n.title }), detail: n.text };
	return { title: n.title, detail: n.text };
}

/** What a notification says, and under it. */
export function noticeText(n: TrayNotice): { title: string; detail: string } {
	switch (n.kind) {
		case 'mail':
			return n.count === 1
				? { title: rpt('New mail in {account}', { account: n.name }), detail: n.subject ? rpt('{name}: {subject}', { name: n.from, subject: n.subject }) : n.from }
				: { title: rpt(['{n} new messages in {account}', '{n} new messages in {account}'], { n: n.count >= 100 ? '99+' : n.count, account: n.name }), detail: n.from ? rpt('Latest from {name}', { name: n.from }) : '' };
		case 'reminder': {
			const title = n.title || t('Untitled');
			const when = n.all_day || !n.start_at ? new Date(`${n.start}T00:00`).toLocaleDateString(locale(), { weekday: 'long', month: 'long', day: 'numeric' }) : dateTimeOf(new Date(n.start_at), locale(), { weekday: 'short' });
			return { title: n.missed ? rpt('Missed while JIG was off: “{title}”', { title }) : rpt('“{title}”', { title }), detail: n.location ? rpt('{when} · {place}', { when, place: n.location }) : when };
		}
		case 'task': {
			const title = n.overdue ? rpt('“{title}” is overdue', { title: n.title }) : n.due.includes('T') ? (dueIsPast(n.due) ? rpt('“{title}” was due at {time}', { title: n.title, time: timeOfDay(new Date(n.due)) }) : rpt('“{title}” is due at {time}', { title: n.title, time: timeOfDay(new Date(n.due)) })) : rpt('“{title}” is due today', { title: n.title });
			return { title, detail: n.list_name };
		}
		case 'notice':
			return toldText(n);
		case 'ssh_key':
			return { title: rpt('The SSH key “{name}” is due to be rotated', { name: n.name }), detail: rpt('Due since {when}', { when: new Date(n.due).toLocaleDateString(locale(), { year: 'numeric', month: 'long', day: 'numeric' }) }) };
		case 'chat':
			return {
				title: n.count === 1 ? (n.agent ? rpt('{agent} replied in “{name}”', { agent: n.agent, name: n.title }) : rpt('A reply in “{name}”', { name: n.title })) : rpt(['{n} replies in “{name}”', '{n} replies in “{name}”'], { n: n.count, name: n.title }),
				detail: n.agent
			};
	}
}

// What was listed last, by id with when it came, to tell what's new; nothing is new at first.
let known: Map<string, number> | null = null;
let loading: Promise<void> | null = null;
let again = false;

export function loadTray(): Promise<void> {
	if (loading) {
		again = true;
		return loading;
	}
	loading = (async () => {
		try {
			do {
				again = false;
				const got = await engineCall<TrayNotice[]>('GET', '/api/notifications', undefined, { quiet: true });
				if (got) {
					if (known) for (const n of got) if ((n.kind === 'mail' || n.kind === 'task' || n.kind === 'ssh_key' || n.kind === 'notice') && (known.get(n.id) ?? -1) < n.at) announce(n);
					known = new Map(got.map((n) => [n.id, n.at]));
					tray.list = got;
				}
			} while (again);
		} finally {
			loading = null;
		}
	})();
	return loading;
}

function announce(n: TrayNotice): void {
	// A workflow's with nothing to show has nothing to open.
	const open = n.kind === 'notice' && !n.show ? undefined : () => void openNotice(n);
	toastSaying(noticeText(n), open);
	playEvent(n.kind === 'mail' ? 'mail' : 'notification', n.kind === 'notice' ? noticeSound(n.sound) : undefined);
}

function toastSaying({ title, detail }: { title: string; detail: string }, open?: () => void): void {
	toast.info(detail ? rpt('{title}: {detail}', { title, detail }) : title, 8000, open ? { label: t('Open'), onclick: open } : undefined, true);
	systemNotify(title, detail, open);
}

// A workflow's toast alone: in the window its run or request came from, or every one.
onWindowEvent((m) => {
	if (m.type !== 'notify' || (m.window && m.window !== CLIENT_ID)) return;
	const target = m.notice.show;
	toastSaying(toldText(m.notice), target ? () => void show(target) : undefined);
	playEvent('notification', noticeSound(m.notice.sound));
});

/** Dismiss notifications, or every one with none given. */
export async function dismissNotices(ids?: string[]): Promise<void> {
	const gone = new Set(ids ?? tray.list.map((n) => n.id));
	tray.list = tray.list.filter((n) => !gone.has(n.id));
	await engineCall('POST', '/api/notifications/dismiss', ids ? { ids } : {}, { quiet: true });
}

/** Show what it's about, and dismiss it. */
export async function openNotice(n: TrayNotice): Promise<void> {
	tray.open = false;
	void dismissNotices([n.id]);
	if (n.kind === 'mail') {
		const [{ mailSpace }, area] = await Promise.all([import('#lib/editors/mail/mail-space.ts'), editorArea('mail')]);
		if (area) mailSpace(area).folder = `${n.account}/${n.folder}`;
	} else if (n.kind === 'reminder') {
		const { showEventPage } = await import('#lib/editors/calendar/event-space.ts');
		await showEventPage(n.event);
	} else if (n.kind === 'task') {
		const { showTask } = await import('#lib/editors/tasks/task-space.ts');
		await showTask(n.task);
	} else if (n.kind === 'ssh_key') {
		const { openPreferences } = await import('#lib/app/top-menus.svelte.ts');
		openPreferences('connections/ssh-keys');
	} else if (n.kind === 'notice') {
		if (n.show) await show(n.show);
	} else await goTo({ chat: n.chat });
}

/** The notifications what the window shows sees (the workspace in front, or a phone's tab): a
    chat's, and an account's mail while its Inbox (or All Inboxes) is shown. */
function seenHere(): string[] {
	if (!tray.list.length) return [];
	const areas = areasOnScreen();
	const chats = new Set(areas.filter((a) => a.type === 'chat').map((a) => (a.spaces.chat as { chat?: string } | undefined)?.chat));
	const mail = areas.filter((a) => a.type === 'mail').map((a) => (a.spaces.mail as { folder?: string } | undefined)?.folder ?? '');
	return tray.list
		.filter((n) => (n.kind === 'chat' && chats.has(n.chat)) || (n.kind === 'mail' && mail.some((f) => f === '' || f === `${n.account}/${n.folder}`)))
		.map((n) => n.id);
}

let timer: ReturnType<typeof setTimeout> | undefined;
onDataChange((c) => {
	if (c.what !== 'notifications' && c.what !== 'reset' && c.what !== '*') return;
	clearTimeout(timer);
	timer = setTimeout(() => void loadTray(), 200);
});

$effect.root(() => {
	// Toasts follow the tray: under it while it's shown, and Do Not Disturb.
	$effect(() => {
		toastView.tray = interfacePrefs.tray;
		toastView.calm = interfacePrefs.do_not_disturb;
		toastView.tray_quiet = tray.open;
	});
	$effect(() => {
		const seen = seenHere();
		if (seen.length) untrack(() => void dismissNotices(seen));
	});
});

void loadTray();

/* A phone's window (docs/editors/window/phone.md), chosen by the page's width alone: one
   editor at a time under a tab bar of Home, Chat, Tasks, Automations and Preferences. Each tab
   is an area apart from the layout (`apart` in ./layout/store), kept in this browser and never
   in layout.json, so a phone never changes the desktop's workspaces or areas. */

import { getContext, setContext } from 'svelte';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { narrowWindow, PHONE_WIDTH } from '#lib/state/narrow.svelte.ts';
import { EDITORS } from '../editors.ts';
import { activeWorkspace, apart, embedded, outerArea, PHONE_HOME, shownAreas, type AreaLeaf, type EditorType } from '../layout.svelte.ts';

export { PHONE_WIDTH };

/** Whether the window is drawn for a phone: the page 480px wide or narrower (`--breakpoint-sm`,
    `#lib/state/narrow.svelte.ts`). */
export const onPhone = (): boolean => narrowWindow();

export type PhoneTab = 'home' | 'chat' | 'tasks' | 'automations' | 'preferences';

/** The tab bar, in order, and the editor each tab starts on. Chat starts on the Chats list, which
    opens a chat into the tab with Back to it (docs/editors/chat/chats-list.md#on-a-phone). */
export const PHONE_TABS: { id: PhoneTab; type: EditorType; readonly icon: string; readonly label: string }[] = [
	{ id: 'home', type: 'dashboard', icon: 'lucide:house', get label() { return t('Home'); } },
	{ id: 'chat', type: 'chats', get icon() { return EDITORS.chat.icon; }, get label() { return t('Chat'); } },
	{ id: 'tasks', type: 'tasks', get icon() { return EDITORS.tasks.icon; }, get label() { return t('Tasks'); } },
	{ id: 'automations', type: 'automations', get icon() { return EDITORS.automations.icon; }, get label() { return t('Automations'); } },
	{ id: 'preferences', type: 'preferences', get icon() { return EDITORS.preferences.icon; }, get label() { return t('Preferences'); } }
];

/** The editors a phone shows. Any other one a tab comes to (a workflow opened from a chat) asks
    for a desktop. */
export const PHONE_EDITORS: ReadonlySet<EditorType> = new Set<EditorType>(['dashboard', 'chat', 'chats', 'tasks', 'task', 'automations', 'preferences']);

/** The tab each editor a tab starts on, or opens into, belongs to: a chat opened from a toast or
    the tray goes to the Chat tab, a task to Tasks, whatever tab is shown. Any other editor turns
    the tab shown into it (a workflow, which asks for a desktop). */
const TAB_OF: Partial<Record<EditorType, PhoneTab>> = {
	chat: 'chat', chats: 'chat', tasks: 'tasks', task: 'tasks', automations: 'automations', preferences: 'preferences'
};

/** The tab that shows an editor of `type`, if it has one of its own. */
export const tabFor = (type: EditorType): PhoneTab | undefined => TAB_OF[type];

export const phone = $state<{ tab: PhoneTab }>({ tab: 'home' });

const STORAGE = 'jig.phone';

const idOf = (tab: PhoneTab) => (tab === 'home' ? PHONE_HOME : `phone-${tab}`);

/** A tab's area. */
export function phoneArea(tab: PhoneTab): AreaLeaf {
	return apart[idOf(tab)];
}

/** The area the phone shows. */
export function phoneShown(): AreaLeaf {
	return phoneArea(phone.tab);
}

/** What the window shows now, for anything that asks what's on screen (a reply's toast, the
    tray's dismissing): on a phone, the tab shown and the areas in its dashboard's widgets, and
    otherwise the workspace in front's. */
export function areasOnScreen(): AreaLeaf[] {
	if (!onPhone()) {
		const ws = activeWorkspace();
		return ws ? shownAreas(ws) : [];
	}
	const shown = phoneShown();
	return [shown, ...Object.values(embedded).map((e) => e.leaf).filter((a) => outerArea(a.id) === shown.id)];
}

/** Every phone tab's area, shown or not: each keeps what it shows, as a workspace in the back
    does (a temporary chat isn't deleted while a tab still holds it). */
export function phoneAreas(): AreaLeaf[] {
	return PHONE_TABS.map((x) => phoneArea(x.id)).filter((a) => !!a);
}

const isTab = (v: unknown): v is PhoneTab => PHONE_TABS.some((x) => x.id === v);
const isObject = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);

/** What this browser kept, or a fresh area for each tab. */
function load(): void {
	let saved: { tab?: unknown; areas?: unknown } = {};
	try {
		saved = JSON.parse(localStorage.getItem(STORAGE) ?? '{}') ?? {};
	} catch {
		// Kept nothing, or can't read it: every tab starts afresh.
	}
	const areas = isObject(saved.areas) ? saved.areas : {};
	for (const tab of PHONE_TABS) {
		const id = idOf(tab.id);
		const was = areas[tab.id];
		const ok = isObject(was) && typeof was.type === 'string' && was.type in EDITORS && isObject(was.spaces);
		apart[id] = ok
			? { ...(was as unknown as AreaLeaf), kind: 'area', id }
			: { kind: 'area', id, type: tab.type, spaces: {}, settings: {} };
	}
	if (isTab(saved.tab)) phone.tab = saved.tab;
}

load();

/** The phone's tabs as this browser keeps them. */
export function phoneSaved(): string {
	return JSON.stringify({ tab: phone.tab, areas: Object.fromEntries(PHONE_TABS.map((x) => [x.id, phoneArea(x.id)])) });
}

/** Keep the phone's tabs in this browser. */
export function keepPhone(json: string): void {
	try {
		localStorage.setItem(STORAGE, json);
	} catch {
		// Private windows and full storage: the tabs last the session.
	}
}

// ── One region at a time ─────────────────────────────────────────────────────

const DOCKED = Symbol('regions docked');

/** Inside an area widget, whose toolbars and sidebars stay docked in the widget on a phone, as on
    a desktop: only a tab's own editor and the file dialog slide theirs in. Call from its setup. */
export function dockRegions(): void {
	setContext(DOCKED, true);
}

/** Whether a toolbar or sidebar here slides in over the screen, as the window's width changes: on
    a phone, and not inside an area widget (`dockRegions`). Call from the region's setup. */
export function slidingRegions(): () => boolean {
	const docked = getContext<boolean | undefined>(DOCKED) ?? false;
	return () => !docked && onPhone();
}

let region: { close: () => void } | null = null;

/** A toolbar or sidebar slid in: the one shown before it closes, so only one covers the editor
    at a time. Returns what to call as it goes. An editor's regions that open as it's shown (its
    own defaults, or left open) are closed by `closeRegion`: on a phone they're opened from the
    header. */
export function regionOpened(close: () => void): () => void {
	const was = region;
	const me = { close };
	region = me;
	was?.close();
	return () => {
		if (region === me) region = null;
	};
}

/** Close the region slid in, if any: a tab or an editor has just been shown. */
export function closeRegion(): void {
	const was = region;
	region = null;
	was?.close();
}

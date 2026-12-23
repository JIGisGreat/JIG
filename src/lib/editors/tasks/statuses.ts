/* Lists' statuses as the Tasks and Task editors draw them (docs/editors/tasks.md#statuses): each
   list's set from the engine, the default set's names translated, colours as CSS, and the lists
   shown merged by name (`status-sets.ts`). */

import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { effectColour } from '#lib/app/appearance.svelte.ts';
import { finished, mergeSets, statusIn, statusKey, type Category, type TaskStatus } from './status-sets.ts';
import { findList, tasks, type Task, type TaskListInfo } from './tasks.svelte.ts';

export { CATEGORIES, finished, statusKey, type Category, type TaskStatus } from './status-sets.ts';

/** The default set's names: shown translated while a list hasn't a set of its own, and given as
    made (`newName`) when it takes one, so it isn't kept in the interface's language. */
const DEFAULT_NAMES: Record<string, { shown: () => string; made: () => string }> = {
	planned: { shown: () => t('Planned'), made: () => newName('Planned') },
	todo: { shown: () => t('To Do'), made: () => newName('To Do') },
	doing: { shown: () => t('Doing'), made: () => newName('Doing') },
	for_review: { shown: () => t('For Review'), made: () => newName('For Review') },
	approved: { shown: () => t('Approved'), made: () => newName('Approved') },
	done: { shown: () => t('Done'), made: () => newName('Done') },
	on_hold: { shown: () => t('On Hold'), made: () => newName('On Hold') },
	cancelled: { shown: () => t('Cancelled'), made: () => newName('Cancelled') }
};

/** The theme's colours a status can have besides an icon's. */
const THEME: Record<string, string> = {
	success: 'var(--colour-feedback-success)',
	warning: 'var(--colour-feedback-warning)',
	info: 'var(--colour-feedback-info)',
	secondary: 'var(--colour-text-secondary)',
	tertiary: 'var(--colour-text-tertiary)'
};

export const statusColour = (c: string | null | undefined): string => (c ? (THEME[c] ?? effectColour(c)) : THEME.tertiary);

/** A status as it's drawn: a board's column, a group of the list view, a Status menu's item. In
    All Lists it stands for every list's status of its name (`key`), and `id` is the first's. */
export interface StatusView {
	id: string;
	key: string;
	label: string;
	icon: string;
	/** As CSS. */
	colour: string;
	category: Category;
}

export const statusView = (s: TaskStatus, own: boolean): StatusView => ({
	id: s.id,
	key: statusKey(s.name),
	label: (!own && DEFAULT_NAMES[s.id]?.shown()) || s.name,
	icon: s.icon || 'lucide:circle',
	colour: statusColour(s.colour),
	category: s.category
});

/** A default status's name as a list's own set is given it. */
export const madeName = (s: TaskStatus): string => DEFAULT_NAMES[s.id]?.made() ?? s.name;

/** The statuses of the lists given: one list's in order, or several merged by name. */
export const statusesOf = (lists: readonly (TaskListInfo | undefined)[]): StatusView[] =>
	mergeSets(lists.flatMap((l) => (l ? [l.statuses.map((s) => statusView(s, l.own_statuses))] : [])));

/** The statuses of the lists the tasks given are in, in the lists' order. */
export function statusesFor(tks: readonly Pick<Task, 'list'>[]): StatusView[] {
	const ids = new Set(tks.map((tk) => tk.list));
	return statusesOf(ids.size === 1 ? [findList([...ids][0])] : tasks.lists.filter((l) => ids.has(l.id)));
}

/** A task's status as it's drawn. */
export function statusOf(tk: Pick<Task, 'list' | 'status'>): StatusView | undefined {
	const l = findList(tk.list);
	const s = l?.statuses.find((x) => x.id === tk.status);
	return l && s ? statusView(s, l.own_statuses) : undefined;
}

/** The id a task takes for a status drawn (a merged one in All Lists): its list's status of that
    name, else the first of its category. */
export function statusFor(tk: Pick<Task, 'list'>, s: StatusView): string {
	return statusIn(findList(tk.list)?.statuses ?? [], s.key, s.category)?.id ?? s.category;
}

/** Whether a task's status goes unsaid in a row: finished, or its list's first open one (To Do). */
export function plainStatus(tk: Pick<Task, 'list' | 'status' | 'category'>): boolean {
	return finished(tk.category) || findList(tk.list)?.statuses.find((s) => s.category === 'open')?.id === tk.status;
}

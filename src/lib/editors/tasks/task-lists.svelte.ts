/* Task lists (docs/automation/tasks.md#model): made, changed, deleted and synced from the
   editor, each change an undo step, over `tasks.svelte.ts`' store. */

import { engineCall } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { deleteSyncedFirst } from '#lib/app/unsent.svelte.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { call, docOf, findList, listUrl, loadTasks, type TaskListInfo } from './tasks.svelte.ts';

/** A new list; with `link`, one of an account's calendars of tasks, synced from its server. */
export async function createList(name = newName('List'), link?: { account: string; url: string }): Promise<TaskListInfo | null> {
	const made = await call<TaskListInfo>('POST', '/api/task-lists', { name, ...link });
	if (!made) return null;
	await loadTasks();
	history.push({
		name: link ? t('Add Task List') : t('New List'),
		undo: async () => {
			await call('DELETE', listUrl(made.id), undefined, true);
			await loadTasks();
		},
		redo: async () => {
			await call('POST', '/api/task-lists', { id: made.id, name: made.name, ...link }, true);
			await loadTasks();
		}
	});
	return made;
}

type ListFields = Pick<TaskListInfo, 'name' | 'icon' | 'icon_colour'>;

/** Change a list's name, icon or icon's colour, as one undo step `name`. */
export async function updateList(id: string, changes: Partial<ListFields>, name: string): Promise<void> {
	const list = findList(id);
	if (!list) return;
	const keys = Object.keys(changes) as (keyof ListFields)[];
	const old = Object.fromEntries(keys.map((k) => [k, list[k] ?? ''])) as Partial<ListFields>;
	if (keys.every((k) => (changes[k] ?? '') === old[k])) return;
	const done = await call<TaskListInfo>('PATCH', listUrl(id), changes);
	if (!done) return;
	await loadTasks();
	const apply = async (c: Partial<ListFields>) => {
		await call('PATCH', listUrl(id), c, true);
		await loadTasks();
	};
	history.push({ name, undo: () => apply(old), redo: () => apply(changes) });
}

export function renameList(id: string, name: string): Promise<void> {
	if (!name.trim()) return Promise.resolve();
	return updateList(id, { name }, t('Rename List'));
}

export function setListIcon(id: string, icon: string, icon_colour: string): Promise<void> {
	return updateList(id, { icon, icon_colour }, t('Change List Icon'));
}

/** Delete a list and its tasks; undoing brings them all back. A synced list is only removed
    from JIG, once its changes are sent or it's asked whether to lose them, and undoing links it
    again, its tasks synced from the server. */
export async function deleteList(id: string): Promise<void> {
	const list = findList(id);
	if (!list || !(await history.mayDelete(list.name))) return;
	const { chat, icon, icon_colour, account, url } = list;
	const statuses = list.own_statuses ? $state.snapshot(list.statuses) : undefined;
	const saved = account
		? { id: list.id, name: list.name, icon, icon_colour, statuses, account, url }
		: { id: list.id, name: list.name, chat, icon, icon_colour, statuses, tasks: list.tasks.map(docOf) };
	if (!(await deleteSyncedFirst(listUrl(id), list.name, 'tasks'))) return;
	await loadTasks();
	history.push({
		name: t('Delete List'),
		deletes: true,
		undo: async () => {
			await call('POST', '/api/task-lists', saved, true);
			await loadTasks();
		},
		redo: async () => {
			await call('DELETE', listUrl(id), undefined, true);
			await loadTasks();
		}
	});
}

/** Sync a list with its account's calendar now: Sync Now, and quietly as a Tasks editor shows it. */
export async function syncList(id: string, quiet = false): Promise<void> {
	await engineCall('POST', `${listUrl(id)}/sync`, undefined, { quiet, record: 'tasks' });
}


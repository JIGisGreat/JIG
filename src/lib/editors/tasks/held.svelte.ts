/* The task lists as the engine has them, shared by every Tasks editor: read whole, and followed
   through `changed` announcements, a change in place, tasks made or moved, or a delete put in the
   lists held, anything else reading them again (docs/architecture/operations/how-it-works.md#keeping-views-current). */

import { onDataChange, report, type DataChange } from '#lib/app/engine.svelte.ts';
import { message, type KeptError } from '#lib/app/errors.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { coalesced } from '#lib/utils/coalesced.ts';
import { isOpen } from './rows.ts';
import type { TaskStatus } from './status-sets.ts';
import type { Task, TaskListInfo } from './tasks.svelte.ts';

/** The lists as the engine gave them, held raw: never changed in place, a list changed is a copy
    of it, so reading thousands of tasks costs no proxy and a task changed is a new object. */
class Held {
	lists = $state.raw<TaskListInfo[]>([]);
	broken = $state.raw<({ id: string } & KeptError)[]>([]);
	/** What a task's workflow can take from the task. */
	events = $state.raw<{ id: string; name: string; description: string }[]>([]);
	/** The default set, for the status editor's Copy From. */
	default_statuses = $state.raw<TaskStatus[]>([]);
	loaded = $state(false);
}

export const tasks = new Held();

export const findList = (id: string | null | undefined) => tasks.lists.find((l) => l.id === id);

export function findTask(id: string | null | undefined): Task | undefined {
	if (!id) return undefined;
	for (const l of tasks.lists) for (const tk of l.tasks) if (tk.id === id) return tk;
	return undefined;
}

let loading = false;

/** Every list read again; asked while a read is under way, which may have been answered before the
    change it's asked for, once more after that one. */
export const loadTasks = coalesced(async () => {
	loading = true;
	try {
		const res = await fetch('/api/tasks');
		if (!res.ok) throw new Error(`engine responded ${res.status}`);
		const body = await res.json();
		tasks.lists = body.lists;
		tasks.broken = body.broken;
		tasks.events = body.events;
		tasks.default_statuses = body.default_statuses ?? [];
		settle();
	} catch (e) {
		report('error', rpt("Couldn't load the tasks: {error}", { error: message(e) }));
	} finally {
		tasks.loaded = true;
		loading = false;
	}
});

/** A list with tasks changed where they are put in place of its own, as a copy: null when one
    isn't there under the same parent (moved, or made since the lists were read), for them to be
    read again. */
function putIn(list: TaskListInfo, changed: Task[]): TaskListInfo | null {
	const order = list.tasks.slice();
	// A few are found by going through the list; more by its index, made once.
	let at: Map<string, number> | undefined;
	const place = (id: string) => (changed.length > 8 ? (at ??= new Map(order.map((x, i) => [x.id, i]))).get(id) : order.findIndex((x) => x.id === id));
	for (const tk of changed) {
		const i = tk.list === list.id ? place(tk.id) : undefined;
		if (i === undefined || i < 0 || order[i].parent !== tk.parent) return null;
		order[i] = tk;
	}
	return { ...list, tasks: order };
}

/** A list with tasks made or moved there put in their places, as a copy: `changed` in its order,
    each after the task `after` names (null for the first), once those `removed` from it and they
    are taken out; null when one of those it goes after isn't there, for them to be read again. */
function placed(list: TaskListInfo, changed: Task[], after: Record<string, string | null>, removed: string[]): TaskListInfo | null {
	const out = new Set([...removed, ...changed.map((x) => x.id)]);
	const order = list.tasks.filter((x) => !out.has(x.id));
	// A run of tasks (a subtask under its task, tasks made together) each goes after the last.
	let last = -1;
	for (const tk of changed) {
		const prev = after[tk.id];
		if (prev === undefined) return null;
		const i = prev === null ? 0 : last >= 0 && order[last].id === prev ? last + 1 : order.findIndex((x) => x.id === prev) + 1;
		if (i === 0 && prev !== null) return null;
		order.splice(i, 0, tk);
		last = i;
	}
	return { ...list, tasks: order };
}

/** A list without tasks deleted, as a copy. */
const without = (list: TaskListInfo, gone: Set<string>): TaskListInfo => ({ ...list, tasks: list.tasks.filter((x) => !gone.has(x.id)) });

/** Tasks deleted, as this tab's request returns their ids (subtasks too), gone at once. */
export function drop(ids: string[]): void {
	const gone = new Set(ids);
	const lists = tasks.lists.filter((l) => l.tasks.some((x) => gone.has(x.id))).map((l) => without(l, gone));
	replaced(lists.map((l) => ({ ...l, open: l.tasks.filter(isOpen).length, count: l.tasks.length })));
}

/** Lists changed, in place of those held. */
const replaced = (changed: TaskListInfo[]) => {
	const by = new Map(changed.map((l) => [l.id, l]));
	tasks.lists = tasks.lists.map((l) => by.get(l.id) ?? l);
};

/** Changed tasks, as this tab's request returns them, shown at once; anything that moved reloads. */
export function put(changed: Task[]): void {
	const by = new Map<string, Task[]>();
	for (const tk of changed) {
		if (!by.has(tk.list)) by.set(tk.list, []);
		by.get(tk.list)!.push(tk);
	}
	const lists: TaskListInfo[] = [];
	for (const [id, those] of by) {
		const list = findList(id);
		const now = list && putIn(list, those);
		if (!now) return void loadTasks();
		lists.push({ ...now, open: now.tasks.filter(isOpen).length });
	}
	replaced(lists);
}

/** A change announced with the tasks it changed in place (docs/architecture/operations/how-it-works.md#keeping-views-current),
    put in place of the list's own rather than reading every list again; false when it can't be. */
function followed(c: DataChange): boolean {
	if (c.what !== 'tasks') return false;
	const list = findList(c.list);
	const now = !list
		? null
		: c.after
			? placed(list, c.tasks ?? [], c.after, c.removed ?? [])
			: c.removed
				? without(list, new Set(c.removed))
				: c.tasks && !c.order
					? putIn(list, c.tasks)
					: null;
	if (!now) return false;
	const counts = { open: c.open ?? now.open, count: c.count ?? now.count, ...(c.unsent !== undefined ? { unsent: c.unsent } : {}) };
	replaced([{ ...now, ...counts }]);
	// A read under way may have been answered before this change.
	if (loading) void loadTasks();
	settle();
	return true;
}

// ── Waiting for a change to be held ──────────────────────────────────────────

const waiting = new Set<() => boolean>();

/** Each wait whose tasks are held now ended. */
function settle(): void {
	for (const w of waiting) if (w()) waiting.delete(w);
}

/** Every task held, by id. */
function heldById(): Map<string, Task> {
	const by = new Map<string, Task>();
	for (const l of tasks.lists) for (const tk of l.tasks) by.set(tk.id, tk);
	return by;
}

/** Resolves once tasks as this tab's request returned them (made or moved) are held, in their
    lists and no older, as the change's announcement puts them, so the lists needn't be read
    again; read again if it hasn't come in a while (a change to more than an announcement
    carries is read again anyway). */
export function landed(want: Task[]): Promise<void> {
	const there = () => {
		const by = want.length > 1 ? heldById() : undefined;
		return want.every((tk) => {
			const h = by ? by.get(tk.id) : findTask(tk.id);
			return !!h && h.list === tk.list && (h.updated ?? 0) >= (tk.updated ?? 0);
		});
	};
	if (!want.length || there()) return Promise.resolve();
	return new Promise((resolve) => {
		const w = () => {
			if (!there()) return false;
			clearTimeout(late);
			resolve();
			return true;
		};
		const late = setTimeout(() => {
			waiting.delete(w);
			void loadTasks().then(resolve);
		}, 2000);
		waiting.add(w);
	});
}

// ── Following changes ────────────────────────────────────────────────────────

let pending: ReturnType<typeof setTimeout> | undefined;

onDataChange((c) => {
	if (!tasks.loaded || (c.what !== 'tasks' && c.what !== '*' && c.what !== 'workflow')) return;
	if (followed(c)) return;
	// A workflow saved or deleted changes what a task's Run button runs.
	clearTimeout(pending);
	pending = setTimeout(() => void loadTasks(), 150);
});

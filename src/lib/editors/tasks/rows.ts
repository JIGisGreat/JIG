/* Tasks as the Tasks editor lists them (./tasks.svelte.ts): the tree in order, walked with a
   stack (subtasks nest to any depth), where a task is, due dates in words, and the filter and
   the rows it leaves. */

import { matches as found } from '#lib/utils/search.ts';
import { findList, tasks, type Task, type TaskListInfo } from './tasks.svelte.ts';
import { finished, statusKey } from './status-sets.ts';
import { locale, t } from '#lib/i18n/i18n.svelte.ts';
import { timeOf } from '#lib/app/time-of-day.ts';

/** Each task's subtasks in order; top-level ones under "". */
export function childrenOf(list: TaskListInfo): Map<string, Task[]> {
	const ids = new Set(list.tasks.map((tk) => tk.id));
	const out = new Map<string, Task[]>();
	for (const tk of list.tasks) {
		const p = tk.parent && ids.has(tk.parent) ? tk.parent : '';
		const under = out.get(p);
		if (under) under.push(tk);
		else out.set(p, [tk]);
	}
	return out;
}

/** The tasks in display order, each followed by its subtasks, with their depth. An explicit stack:
    subtasks nest to any depth. */
export function treeOf(list: TaskListInfo): { task: Task; depth: number }[] {
	const kids = childrenOf(list);
	const out: { task: Task; depth: number }[] = [];
	const seen = new Set<string>();
	const stack = [...(kids.get('') ?? [])].reverse().map((task) => ({ task, depth: 0 }));
	while (stack.length) {
		const item = stack.pop()!;
		if (seen.has(item.task.id)) continue;
		seen.add(item.task.id);
		out.push(item);
		const under = kids.get(item.task.id) ?? [];
		for (let i = under.length - 1; i >= 0; i--) stack.push({ task: under[i], depth: item.depth + 1 });
	}
	for (const task of list.tasks) if (!seen.has(task.id)) out.push({ task, depth: 0 });
	return out;
}

/** The lists' tasks looked up many at once, as a batch over thousands needs (finding each by a
    scan is quadratic): where each is, its subtree and its place, each list walked once. Of the
    tasks as they are when it's made. */
export function taskIndex() {
	const at = new Map<string, { list: TaskListInfo; task: Task; i: number }>();
	for (const list of tasks.lists) list.tasks.forEach((task, i) => at.has(task.id) || at.set(task.id, { list, task, i }));
	const trees = new Map<string, { rows: ReturnType<typeof treeOf>; pos: Map<string, number> }>();
	const tree = (list: TaskListInfo) => {
		let got = trees.get(list.id);
		if (!got) {
			const rows = treeOf(list);
			trees.set(list.id, (got = { rows, pos: new Map(rows.map((x, i) => [x.task.id, i])) }));
		}
		return got;
	};
	/** A task and everything under it, in display order. */
	const subtree = (id: string): Task[] => {
		const found = at.get(id);
		if (!found) return [];
		const { rows, pos } = tree(found.list);
		const i = pos.get(id)!;
		const out = [rows[i].task];
		for (let j = i + 1; j < rows.length && rows[j].depth > rows[i].depth; j++) out.push(rows[j].task);
		return out;
	};
	return {
		find: (id: string | null | undefined): Task | undefined => (id ? at.get(id)?.task : undefined),
		subtree,
		/** Where a task is: its list, parent, and the task after it and its subtasks in the list
		    (to put it back before). */
		place(id: string): { list: string; parent: string | null; before: string | null } | null {
			const found = at.get(id);
			if (!found) return null;
			const { list, task, i } = found;
			const inside = new Set(subtree(id).map((x) => x.id));
			let after = i;
			while (after < list.tasks.length && inside.has(list.tasks[after].id)) after++;
			return { list: list.id, parent: task.parent, before: list.tasks[after]?.id ?? null };
		}
	};
}

/** A task and everything under it, in display order. */
export const subtreeOf = (list: TaskListInfo, id: string): Task[] => {
	const tree = treeOf(list);
	const i = tree.findIndex((x) => x.task.id === id);
	if (i < 0) return [];
	const out = [tree[i].task];
	for (let j = i + 1; j < tree.length && tree[j].depth > tree[i].depth; j++) out.push(tree[j].task);
	return out;
};

/** Where one task is (`taskIndex`'s `place`). */
export const placeOf = (id: string) => taskIndex().place(id);

/** The fields a task is saved with, to bring it back. */

// ── Due dates ────────────────────────────────────────────────────────────────

/** When it's due by: a date alone is due by the end of that day. */
export function dueAt(due: string): Date {
	const d = new Date(due.length === 10 ? `${due}T00:00` : due);
	if (due.length === 10) d.setDate(d.getDate() + 1);
	return d;
}

/** none | overdue | today | week (the next seven days) | later; as the engine's `due_bucket`. */
export function dueBucket(tk: Pick<Task, 'due'>, now = new Date()): 'none' | 'overdue' | 'today' | 'week' | 'later' {
	if (!tk.due) return 'none';
	if (dueAt(tk.due) <= now) return 'overdue';
	const day = new Date(`${tk.due.slice(0, 10)}T00:00`);
	const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
	const days = Math.round((day.getTime() - today.getTime()) / 86400000);
	if (days === 0) return 'today';
	return days < 7 ? 'week' : 'later';
}

/** "Today", "Tomorrow 17:00", "Fri 9 Oct", "9 Oct 2027". */
export function dueText(due: string, now = new Date()): string {
	const day = new Date(`${due.slice(0, 10)}T00:00`);
	const at = due.length > 10 ? timeOf(new Date(due), locale()) : '';
	const time = at ? ` ${at}` : '';
	const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
	const days = Math.round((day.getTime() - today.getTime()) / 86400000);
	if (days === 0) return at ? t('Today {time}', { time: at }) : t('Today');
	if (days === 1) return at ? t('Tomorrow {time}', { time: at }) : t('Tomorrow');
	if (days === -1) return at ? t('Yesterday {time}', { time: at }) : t('Yesterday');
	const opts: Intl.DateTimeFormatOptions =
		days > 1 && days < 7
			? { weekday: 'short', day: 'numeric', month: 'short' }
			: day.getFullYear() === now.getFullYear()
				? { day: 'numeric', month: 'short' }
				: { day: 'numeric', month: 'short', year: 'numeric' };
	return `${day.toLocaleDateString(locale(), opts)}${time}`;
}

/** A status of every category but done and cancelled is open, as the engine has it
    (`task_statuses.UNFINISHED`). */
export const isOpen = (tk: Pick<Task, 'category'>) => !finished(tk.category);

/** Who it's assigned to, in words. */
export const assigneeText = (a: string | null) => (a === 'user' ? t('You') : a ? a.replace(/^agent:/, '') : t('Nobody'));

// ── Filters (as the engine's `matches`, docs/automation/tasks.md#operations-and-nodes) ──────────

export interface TaskFilter {
	/** Open, any, or a status by its key (its name, case aside: `statusKey`), which in All Lists is
	    every list's status of that name. */
	status: string;
	assignee: 'anyone' | 'user' | 'agents' | 'nobody';
	due: 'any' | 'overdue' | 'today' | 'week' | 'none';
	tag: string;
	query: string;
}

export function matches(tk: Task, f: TaskFilter, now = new Date(), status = true): boolean {
	if (status) {
		if (f.status === 'open' && !isOpen(tk)) return false;
		if (f.status !== 'open' && f.status !== 'any' && statusKey(tk.status_name) !== f.status && tk.status !== f.status) return false;
	}
	if (f.assignee === 'user' && tk.assignee !== 'user') return false;
	if (f.assignee === 'agents' && !tk.assignee?.startsWith('agent:')) return false;
	if (f.assignee === 'nobody' && tk.assignee !== null) return false;
	const tag = f.tag.trim().toLowerCase();
	if (tag && !tk.tags.some((x) => x.toLowerCase() === tag)) return false;
	if (f.due !== 'any') {
		const b = dueBucket(tk, now);
		if (f.due === 'week' && !['overdue', 'today', 'week'].includes(b)) return false;
		if (f.due === 'today' && !['overdue', 'today'].includes(b)) return false;
		if ((f.due === 'overdue' || f.due === 'none') && b !== f.due) return false;
	}
	return found(f.query, tk.title, tk.notes, ...tk.tags);
}

export interface TaskRow {
	task: Task;
	depth: number;
	/** Shown only because a subtask passes the filter. */
	dim: boolean;
	/** How many subtasks it has (shown or not). */
	children: number;
	/** Ticked off a moment ago and kept, fading, though the filter hides it now. */
	fading?: boolean;
}

/** A list's rows: the tasks that pass the filter, each under its parents (shown faded when they
    don't pass themselves), without the subtasks of folded tasks. */
export function rowsOf(list: TaskListInfo, f: TaskFilter, folded: Set<string>, now = new Date(), status = true, keep?: ReadonlySet<string>): TaskRow[] {
	const kids = childrenOf(list);
	const parent = new Map(list.tasks.map((tk) => [tk.id, tk.parent]));
	const shown = new Set<string>();
	const passing = new Set<string>();
	for (const tk of list.tasks) {
		if (!matches(tk, f, now, status) && !keep?.has(tk.id)) continue;
		passing.add(tk.id);
		let id: string | null | undefined = tk.id;
		while (id && !shown.has(id)) {
			shown.add(id);
			id = parent.get(id);
		}
	}
	const out: TaskRow[] = [];
	let hide_below = Infinity;
	for (const { task, depth } of treeOf(list)) {
		if (depth <= hide_below) hide_below = Infinity;
		if (depth > hide_below || !shown.has(task.id)) continue;
		const fading = !!keep?.has(task.id) && !matches(task, f, now, status);
		out.push({ task, depth, dim: !passing.has(task.id), children: kids.get(task.id)?.length ?? 0, ...(fading ? { fading } : {}) });
		if (folded.has(task.id)) hide_below = depth;
	}
	return out;
}

/** The task just before this one among its siblings (to make it a subtask of), if any. */
export function siblingBefore(tk: Task): Task | undefined {
	const list = findList(tk.list);
	if (!list) return undefined;
	const sibs = childrenOf(list).get(tk.parent && list.tasks.some((x) => x.id === tk.parent) ? tk.parent : '') ?? [];
	const i = sibs.findIndex((x) => x.id === tk.id);
	return i > 0 ? sibs[i - 1] : undefined;
}

/** Every tag in use, for the filter. */
export function allTags(): string[] {
	const seen = new Map<string, string>();
	for (const l of tasks.lists) for (const tk of l.tasks) for (const tag of tk.tags) if (!seen.has(tag.toLowerCase())) seen.set(tag.toLowerCase(), tag);
	return [...seen.values()].sort((a, b) => a.localeCompare(b));
}

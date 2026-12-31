/* One Tasks editor's state (docs/editors/tasks.md): the lists shown, their tasks as a list grouped
   by status or as a board, the selection, and what acts on tasks. TasksEditor.svelte makes one per
   area; its menus and keys are in `tasks-menus.ts`. */

import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { viewFor } from '#lib/app/interface.svelte.ts';
import { layout, space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { nameInSidebar } from '#lib/app/edit-in-sidebar.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { nextAfter } from '#lib/app/select-many.ts';
import { shows } from '#lib/app/project.svelte.ts';
import type TaskListsPanel from './TaskListsPanel.svelte';
import type TaskRows from './TaskRows.svelte';
import {
	ALL_LISTS, createTask, deleteTask, deleteTasks, findList, findTask, INBOX, isOpen, matches, placeOf, rowsOf, siblingBefore, statusesOf,
	statusFor, statusKey, subtreeOf, taskIndex, tasks, treeOf, updateTask, updateTasks,
	type StatusView, type Task, type TaskFilter, type TaskListInfo, type TaskRow
} from './tasks.svelte.ts';

export interface TasksSpace extends Record<string, unknown> {
	/** `all` or a list id. */
	list:     string;
	selected: string | null;
	/** With `selected`, what else is selected. */
	picked?:  string[];
	lists:    boolean;
	sidebar:  boolean;
	filter:   TaskFilter;
	/** Tasks whose subtasks are hidden. */
	folded:   string[];
	/** Status groups that are closed, by their keys (`statusKey`). */
	closed:   string[];
	/** The lists' Chats section is open (docs/editors/tasks.md#layout). */
	chats?:   boolean;
	/** In a project, what's outside it too (docs/library/projects.md#being-in-a-project). */
	all_projects?: boolean;
}

/** How long a task ticked off in the list stays, fading, before the filter hides it. */
const FADING_MS = 1500;

export const NO_FILTER: TaskFilter = { status: 'open', assignee: 'anyone', due: 'any', tag: '', query: '' };

export const toggle = (list: string[], v: string): string[] => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

/** An area's Tasks editor state, made the first time. */
export function tasksSpace(area: AreaLeaf): TasksSpace {
	const sp = area_space<TasksSpace>(area, 'tasks', () => ({
		list: INBOX, selected: null, lists: true, sidebar: true,
		filter: { ...NO_FILTER }, folded: [], closed: []
	}));
	// A filter set in part, by a dashboard's wire (`editor-sockets.ts`), has the rest as none.
	if (Object.keys(NO_FILTER).some((k) => !(k in sp.filter))) sp.filter = { ...NO_FILTER, ...sp.filter };
	return sp;
}

/** Show a task list in a Tasks editor, nothing in it selected (the command palette's). */
export async function showTaskList(id: string): Promise<void> {
	const area = await editorArea('tasks');
	if (area) Object.assign(tasksSpace(area), { list: id, selected: null, picked: [] });
}

export class TasksView {
	readonly #area: AreaLeaf;
	readonly #space: TasksSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	/** The area's state for the Tasks editor, kept with the layout. */
	get space(): TasksSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = tasksSpace(area);
		this.pk = new Picking(this.#space, () => this.ids, (id) => this.select(id));
	}

	/** The tasks selected (docs/editors/window/area-header.md#selecting-many), the one shown among
	 * them. */
	readonly pk: Picking;

	/** A clock for "Today" and overdue, moved on by the editor while it's open. */
	now = $state(new Date());

	// The parts that act on what they show.
	rows: TaskRows | undefined = $state();
	lists: TaskListsPanel | undefined = $state();
	/** The list or task whose Icon dialog is open. */
	icon_for = $state<{ kind: 'list' | 'task'; id: string } | null>(null);
	/** The list whose Edit Statuses dialog is open. */
	statuses_for = $state<string | null>(null);
	quick: HTMLDivElement | undefined = $state();

	/** A list or a board (docs/editors/window/toolbar-and-sidebar.md#view-options). */
	display = $derived(viewFor(this.area).display as 'list' | 'board');
	all = $derived(this.space.list === ALL_LISTS);
	/** The lists listed: in the window's project, the lists it has whole, and of the others the
	    tasks it has (the Inbox always), unless All Projects is on. */
	scoped_lists = $derived(tasks.lists.flatMap((l) => this.#scoped(l) ?? []));
	current = $derived(this.all ? undefined : (this.#listed(this.space.list) ?? this.#listed(INBOX)));
	shown_lists = $derived(this.all ? this.scoped_lists : this.current ? [this.current] : []);

	#listed(id: string): TaskListInfo | undefined {
		return this.scoped_lists.find((l) => l.id === id);
	}

	#scoped(l: TaskListInfo): TaskListInfo | undefined {
		if (shows(`task_list:${l.id}`, this.space.all_projects)) return l;
		const own = l.tasks.filter((tk) => shows(`task:${tk.id}`));
		return own.length || l.id === INBOX ? { ...l, tasks: own, open: own.filter(isOpen).length } : undefined;
	}
	selected = $derived(findTask(this.space.selected));

	/** The statuses of the lists shown, merged by name in All Lists (docs/editors/tasks.md#statuses). */
	statuses = $derived(statusesOf(this.shown_lists));

	/** Tasks just ticked off in the list, by id, with the status they had: kept in place, fading,
	    for a moment though the filter hides them (docs/editors/tasks.md#the-tasks). */
	fading = $state<Record<string, string>>({});
	/** The tasks ticked off here that the filter has hidden since, by id. */
	done_here = $state<string[]>([]);
	/** How many of them are still done: "1 done · Show". One opened again (unticked, or by
	    undo) isn't counted. */
	hidden_done = $derived(this.done_here.filter((id) => { const tk = findTask(id); return !!tk && !isOpen(tk); }).length);
	/** Each fading task's timer, so ticking it again or unticking it starts or stops only its own. */
	#timers = new Map<string, ReturnType<typeof setTimeout>>();

	/** List view: rows grouped by the status of their top-level task. */
	sections = $derived.by(() => {
		const folded = new Set(this.space.folded);
		const keep = new Set(Object.keys(this.fading));
		const by = new Map<string, TaskRow[]>(this.statuses.map((s) => [s.key, []]));
		const first = this.statuses.find((s) => s.category === 'open')?.key ?? '';
		for (const list of this.shown_lists) {
			let group = first;
			for (const row of rowsOf(list, this.space.filter, folded, this.now, true, keep)) {
				// Only those kept are looked up: a key missing from `fading` is one more to follow.
				const name = statusKey((keep.has(row.task.id) ? this.fading[row.task.id] : undefined) ?? row.task.status_name);
				if (row.depth === 0) group = by.has(name) ? name : first;
				by.get(group)?.push(row);
			}
		}
		return this.statuses.map((status) => ({ status, rows: by.get(status.key)! })).filter((s) => s.rows.length);
	});

	/** Board view: a column for each status, with every task that passes the filter, whatever its
	    status. */
	columns = $derived.by(() => {
		const by = new Map<string, Task[]>(this.statuses.map((s) => [s.key, []]));
		for (const l of this.shown_lists)
			for (const r of treeOf(l)) if (matches(r.task, this.space.filter, this.now, false)) by.get(statusKey(r.task.status_name))?.push(r.task);
		return this.statuses.map((status) => ({ status, cards: by.get(status.key)! }));
	});

	/** What Up and Down move through, in order. */
	order = $derived(
		this.display === 'board'
			? this.columns.flatMap((c) => c.cards)
			: this.sections.filter((s) => !this.space.closed.includes(s.status.key)).flatMap((s) => s.rows.map((r) => r.task))
	);

	ids = $derived(this.order.map((tk) => tk.id));

	/** Every task selected, in order. */
	chosen = $derived(this.order.filter((tk) => this.pk.marked.has(tk.id)));
	/** Those whose parent isn't selected too: what moves or goes takes its subtasks with it. */
	roots = $derived(this.chosen.filter((tk) => !this.#inChosen(tk.parent)));

	#inChosen(id: string | null): boolean {
		for (let tk = findTask(id); tk; tk = findTask(tk.parent)) if (this.pk.marked.has(tk.id)) return true;
		return false;
	}

	total = $derived(this.shown_lists.reduce((n, l) => n + l.tasks.length, 0));
	add_to = $derived(this.current ?? findList(INBOX));

	// ── Selection ───────────────────────────────────────────────────────────

	select(id: string): void {
		const tk = findTask(id);
		if (!tk) return;
		// A task in another list (a link to it): show that list.
		if (!this.all && tk.list !== this.space.list) this.space.list = tk.list;
		this.space.selected = id;
		// Clicked again, it's the active task again, after a Task editor showed another.
		layout.activeTask = id;
	}

	/** A task clicked: selected as a list's rows are, and the active task again if it's shown. */
	click(e: MouseEvent, id: string): void {
		this.pk.click(e, id);
		if (this.space.selected === id) layout.activeTask = id;
	}

	/** Up and Down: the next or previous task shown. */
	step(by: 1 | -1): void {
		const { order } = this;
		if (!order.length) return;
		const i = order.findIndex((tk) => tk.id === this.space.selected);
		this.pk.clear();
		this.space.selected = order[Math.min(order.length - 1, Math.max(0, i < 0 ? 0 : i + by))].id;
	}

	/** Name it: in place in the list; on the board in the sidebar's Title, its text selected, so
	    what's typed names it rather than pressing New again or acting as a shortcut. */
	rename(id: string): void {
		this.space.selected = id;
		if (this.display === 'list') void this.rows?.rename(id);
		else void nameInSidebar(this.area, () => (this.space.sidebar = true), 'title');
	}

	// ── Actions ─────────────────────────────────────────────────────────────

	/** A task ticked off (`done`) or opened again with its check box in the list. Ticked: kept,
	    fading, while the filter would hide it at once, then counted among those done. Unticked:
	    no longer fading, nor counted. */
	ticked(tk: Task, done = true): void {
		this.#stopFading(tk.id);
		if (!done) {
			this.done_here = this.done_here.filter((id) => id !== tk.id);
			return;
		}
		if (this.space.filter.status !== 'open' || !isOpen(tk)) return;
		this.fading = { ...this.fading, [tk.id]: tk.status_name };
		this.#timers.set(tk.id, setTimeout(() => {
			this.#stopFading(tk.id);
			const now = findTask(tk.id);
			if (now && !isOpen(now) && this.space.filter.status === 'open' && !this.done_here.includes(tk.id)) this.done_here = [...this.done_here, tk.id];
		}, FADING_MS));
	}

	#stopFading(id: string): void {
		clearTimeout(this.#timers.get(id));
		this.#timers.delete(id);
		if (id in this.fading) {
			const { [id]: _, ...rest } = this.fading;
			this.fading = rest;
		}
	}

	/** Those counted as done here forgotten: the list or filter they were hidden from changed. */
	forgetDone(): void {
		this.done_here = [];
	}

	/** "Show": the done tasks shown with the rest. */
	showDone(): void {
		this.space.filter.status = 'any';
		this.done_here = [];
	}

	async quickAdd(e: KeyboardEvent): Promise<void> {
		e.stopPropagation();
		const input = e.currentTarget as HTMLInputElement;
		if (e.key === 'Escape') return input.blur();
		if (e.key !== 'Enter') return;
		const title = input.value.trim();
		if (!title) return;
		input.value = '';
		const made = await createTask({ title, list: this.add_to?.id });
		if (made) this.space.selected = made.id;
	}

	async newTask(): Promise<void> {
		if (this.display === 'list' && this.quick) {
			this.quick.querySelector('input')?.focus();
			return;
		}
		const made = await createTask({ title: newName('Task'), list: this.add_to?.id });
		if (made) this.rename(made.id);
	}

	async addSubtask(tk: Task): Promise<void> {
		const made = await createTask({ title: newName('Subtask'), list: tk.list, parent: tk.id }, t('New Subtask'));
		if (!made) return;
		this.space.folded = this.space.folded.filter((x) => x !== tk.id);
		this.rename(made.id);
	}

	remove(tk: Task | undefined): void {
		if (!tk) return;
		const { order } = this;
		const i = order.findIndex((x) => x.id === tk.id);
		const next = order.slice(i + 1).find((x) => x.parent !== tk.id) ?? order[i - 1];
		// The next is selected only once the delete goes ahead: a Cancel keeps this one.
		void deleteTask(tk.id, () => (this.space.selected = next && next.id !== tk.id ? next.id : null));
	}

	// ── Several selected, each one undo step ────────────────────────────────

	/** Each of them given a status drawn, its own list's of that name (docs/editors/tasks.md#statuses). */
	statusMany(status: StatusView): void {
		const ids = this.chosen.filter((tk) => statusFor(tk, status) !== tk.status).map((tk) => tk.id);
		void updateTasks(ids, (tk) => ({ status: statusFor(tk, status) }), status.category === 'done' ? t('Complete Tasks') : t('Change Status'));
	}

	moveMany(list: string): void {
		void updateTasks(this.roots.filter((tk) => tk.list !== list).map((tk) => tk.id), { list }, t('Move Tasks'));
	}

	/** The task the selected become subtasks of: the one above the first that isn't selected. */
	above = $derived.by(() => {
		let tk = this.roots[0] && siblingBefore(this.roots[0]);
		while (tk && this.pk.marked.has(tk.id)) tk = siblingBefore(tk);
		return tk;
	});

	/** Tab: every one selected a subtask of the task above the first. */
	indentMany(): void {
		const above = this.above;
		if (!above) return;
		this.space.folded = this.space.folded.filter((x) => x !== above.id);
		void updateTasks(this.roots.map((tk) => tk.id), { list: above.list, parent: above.id }, t('Make Subtasks'));
	}

	removeMany(): void {
		const { roots } = this;
		const index = taskIndex();
		const gone = roots.flatMap((tk) => {
			const under = index.subtree(tk.id);
			return under.length ? under.map((x) => x.id) : [tk.id];
		});
		const next = nextAfter(this.ids, gone);
		void deleteTasks(roots.map((tk) => tk.id), () => {
			this.pk.clear();
			this.space.selected = next;
		});
	}

	/** Tab: a subtask of the task above it. */
	indent(tk: Task): void {
		const above = siblingBefore(tk);
		if (!above) return;
		this.space.folded = this.space.folded.filter((x) => x !== above.id);
		void updateTask(tk.id, { parent: above.id }, t('Make Subtask'));
	}

	/** Shift+Tab: out of its parent, just after it. */
	outdent(tk: Task): void {
		const parent = findTask(tk.parent);
		if (!parent) return;
		void updateTask(tk.id, { parent: parent.parent, before: placeOf(parent.id)?.before ?? null }, t('Move Out of Subtasks'));
	}
}

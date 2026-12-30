/* Tasks (docs/automation/tasks.md), as the engine has them: shared by every Tasks editor, and
   followed through `changed` announcements, so a workflow or another tab changing one shows at
   once. Changes made here are undo steps (docs/editors/window/saving-and-undo.md#undo); undoing a
   delete brings the task back with its id, subtasks, place and history. */

import { engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { engineText, errorText, message, type EngineMessage, type KeptError } from '#lib/app/errors.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import type { Binding, TargetInfo } from '#lib/graph/WorkflowTarget.svelte';
import { isOpen, placeOf, taskIndex } from './rows.ts';
import { finished, type Category, type TaskStatus } from './status-sets.ts';
export { setSection, showTask, taskShown, taskSpace, type TaskSpace } from './task-space.ts';

export {
	allTags, assigneeText, childrenOf, dueAt, dueBucket, dueText, isOpen, matches, placeOf, rowsOf, siblingBefore, subtreeOf, taskIndex, treeOf,
	type TaskFilter, type TaskRow
} from './rows.ts';
export {
	CATEGORIES, finished, plainStatus, statusColour, statusesFor, statusesOf, statusFor, statusKey, statusOf, statusView,
	type Category, type StatusView, type TaskStatus
} from './statuses.ts';

export type Priority = 'low' | 'medium' | 'high' | 'critical';

export const PRIORITIES: { value: Priority; label: string; icon: string; colour: string }[] = [
	{ value: 'low', get label() { return t('Low'); }, icon: 'lucide:arrow-down', colour: 'var(--colour-feedback-success)' },
	{ value: 'medium', get label() { return t('Medium'); }, icon: 'lucide:minus', colour: 'var(--colour-feedback-info)' },
	{ value: 'high', get label() { return t('High'); }, icon: 'lucide:arrow-up', colour: 'var(--colour-feedback-warning)' },
	{ value: 'critical', get label() { return t('Critical'); }, icon: 'lucide:flame', colour: 'var(--colour-feedback-error)' }
];

export interface TaskLink {
	kind: 'workflow' | 'run' | 'chat' | 'file' | 'task' | 'url';
	target: string;
	label?: string;
}

/** A change in a task's history, in the language shown. */
export const changeText = (h: TaskChange) => engineText(h.text, h.said, t.engine);

export interface TaskChange {
	at: number;
	by?: { kind: string; text?: string };
	text: string;
	/** `text` as its message (docs/architecture/i18n/engine.md#the-engines-messages); none in a change
	    from before. */
	said?: EngineMessage;
	run?: string;
	status?: string;
	/** The chat an agent's reply to the run went to. */
	chat?: string;
}

export interface Task {
	id: string;
	title: string;
	notes: string;
	/** The id of one of its list's statuses (docs/automation/tasks.md#statuses-per-list). */
	status: string;
	/** Its status's name and category, as the engine gives them. */
	status_name: string;
	category: Category;
	/** "user", "agent:<id>", or null for nobody. */
	assignee: string | null;
	parent: string | null;
	/** "2026-10-06" or "2026-10-06T17:00", local. */
	due: string | null;
	priority: Priority | null;
	tags: string[];
	/** Drawn before its title (an Iconify name), in its colour (`primary`, `accent`, `#rrggbb`). */
	icon: string | null;
	icon_colour: string | null;
	links: TaskLink[];
	run: { workflow?: string } | null;
	inputs: Record<string, Binding>;
	created: number;
	updated: number;
	completed: number | null;
	by: { kind: string; text?: string };
	history: TaskChange[];
	/** The list it's in. */
	list: string;
	target?: TargetInfo;
	/** In a synced list, changed here and not yet sent to its server. */
	not_synced?: boolean;
}

export interface TaskListInfo {
	id: string;
	name: string;
	/** The chat whose list it is (docs/automation/tasks.md#chats-lists). */
	chat?: string | null;
	/** Its icon (an Iconify name) and the icon's colour (docs/editors/tasks.md#layout). */
	icon?: string | null;
	icon_colour?: string | null;
	/** Its statuses in order, and whether they're its own or the default set, whose names are
	    translated (docs/automation/tasks.md#statuses-per-list). */
	statuses: TaskStatus[];
	own_statuses: boolean;
	open: number;
	count: number;
	tasks: Task[];
	/** Synced with a calendar of tasks on this account's server (docs/communication/calendar.md#tasks-over-caldav),
	    null for a list kept only in JIG: its address, whether the server lets it only be read,
	    what went wrong when it was last synced, and how many changes are still to send. */
	account?: string | null;
	account_name?: string;
	url?: string;
	read_only?: boolean;
	error?: string | null;
	error_said?: EngineMessage | null;
	unsent?: number;
}

export const INBOX = 'inbox';
/** The Tasks editor showing every list. */
export const ALL_LISTS = 'all';

export const tasks = $state<{
	lists: TaskListInfo[];
	broken: ({ id: string } & KeptError)[];
	/** What a task's workflow can take from the task. */
	events: { id: string; name: string; description: string }[];
	/** The default set, for the status editor's Copy From. */
	default_statuses: TaskStatus[];
	loaded: boolean;
}>({ lists: [], broken: [], events: [], default_statuses: [], loaded: false });

export const findList = (id: string | null | undefined) => tasks.lists.find((l) => l.id === id);

/** A list's icon: its own, or the Inbox's, a chat's or any list's. */
export const listIcon = (l: Pick<TaskListInfo, 'id' | 'chat' | 'icon'>): string =>
	l.icon || (l.id === INBOX ? 'lucide:inbox' : l.chat ? 'lucide:message-square' : 'lucide:list');

export function findTask(id: string | null | undefined): Task | undefined {
	if (!id) return undefined;
	for (const l of tasks.lists) for (const tk of l.tasks) if (tk.id === id) return tk;
	return undefined;
}
/** A task as it's sent back to the engine: what the engine works out left out. */
export function docOf(tk: Task): Record<string, unknown> {
	const { target: _t, list: _l, status_name: _n, category: _c, not_synced: _s, ...doc } = $state.snapshot(tk) as Task;
	return doc;
}

/** A task as undo brings it back: its document, with its status's name and category, by which the
    engine carries it if the status was deleted meanwhile. */
const backDoc = (tk: Task): Record<string, unknown> => ({ ...docOf(tk), status_name: tk.status_name, category: tk.category });

// ── Loading ──────────────────────────────────────────────────────────────────

let loading: Promise<void> | null = null;

export function loadTasks(): Promise<void> {
	loading ??= (async () => {
		try {
			const res = await fetch('/api/tasks');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			const body = await res.json();
			tasks.lists = body.lists;
			tasks.broken = body.broken;
			tasks.events = body.events;
			tasks.default_statuses = body.default_statuses ?? [];
		} catch (e) {
			report('error', rpt("Couldn't load the tasks: {error}", { error: message(e) }));
		} finally {
			tasks.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

/** A request to the engine, its error reported unless `quiet` (an undo step's, which rethrows). */
export async function call<T>(method: string, path: string, body?: unknown, quiet = false): Promise<T | null> {
	return engineCall<T>(method, path, body, { quiet, rethrow: quiet, record: 'tasks' });
}

/** Changed tasks, shown at once; anything that moved reloads. */
function put(changed: Task[]): void {
	const places = new Map<string, Map<string, number>>();
	for (const tk of changed) {
		const list = findList(tk.list);
		if (list && !places.has(list.id)) places.set(list.id, new Map(list.tasks.map((x, i) => [x.id, i])));
		const i = list && places.get(list.id)!.get(tk.id);
		if (list && i !== undefined) list.tasks[i] = tk;
		else void loadTasks();
	}
	for (const id of places.keys()) {
		const list = findList(id)!;
		list.open = list.tasks.filter(isOpen).length;
	}
}

const taskUrl = (id: string) => `/api/tasks/${encodeURIComponent(id)}`;
export const listUrl = (id: string) => `/api/task-lists/${encodeURIComponent(id)}`;

// ── Tasks ────────────────────────────────────────────────────────────────────

export interface NewTask extends Partial<Omit<Task, 'list' | 'target'>> {
	list?: string;
	before?: string | null;
}

/** A new task; undoing deletes it. */
export async function createTask(doc: NewTask, name = t('New Task')): Promise<Task | null> {
	const made = await call<Task>('POST', '/api/tasks', doc);
	if (!made) return null;
	await loadTasks();
	const where = placeOf(made.id);
	const saved = backDoc(made);
	history.push({
		name,
		undo: async () => {
			await call('DELETE', taskUrl(made.id), undefined, true);
			await loadTasks();
		},
		redo: async () => {
			await call('POST', '/api/tasks', { ...saved, list: where?.list, before: where?.before }, true);
			await loadTasks();
		}
	});
	return made;
}

export type TaskChanges = Partial<Omit<Task, 'id' | 'target' | 'history' | 'created' | 'updated' | 'completed' | 'by' | 'status_name' | 'category'>> & {
	before?: string | null;
};

const MOVES = ['list', 'parent', 'before'] as const;

/** Change a task's fields, or move it (`list`, `parent`, `before`) with its subtasks; one undo step
    named `name` ("Rename Task"). */
export const updateTask = async (id: string, changes: TaskChanges, name = t('Change Task')): Promise<boolean> =>
	(await updateTasks([id], changes, name)) > 0;

/** Change several tasks alike in one request, one undo step, and say how many changed; `changes`
    can be each one's (a status of its own list's). Moved, they keep the order given, and the
    lists are read again. Undoing moves them back last first, each before the task it was before. */
export async function updateTasks(ids: string[], changes: TaskChanges | ((tk: Task) => TaskChanges), name: string): Promise<number> {
	const into = history.into;
	const was = new Map<string, Record<string, unknown>>();
	const want = new Map<string, TaskChanges>();
	const index = taskIndex();
	for (const id of ids) {
		const tk = index.find(id);
		if (!tk) continue;
		const c = typeof changes === 'function' ? changes(tk) : changes;
		const before = docOf(tk);
		const w: Record<string, unknown> = {};
		for (const k of Object.keys(c)) if (!MOVES.includes(k as (typeof MOVES)[number])) w[k] = before[k];
		was.set(id, MOVES.some((k) => k in c) ? { ...w, ...index.place(id) } : w);
		want.set(id, c);
	}
	const moving = [...want.values()].some((c) => MOVES.some((k) => k in c));
	const apply = async (each: Record<string, unknown>[], quiet: boolean): Promise<string[]> => {
		if (!each.length) return [];
		const res = await call<Task[]>('PATCH', '/api/tasks', each, quiet);
		if (!res) return [];
		if (moving) await loadTasks();
		else put(res);
		return res.map((tk) => tk.id);
	};
	const done = await apply([...want].map(([id, c]) => ({ ...c, id })), false);
	if (done.length) history.push({
		name,
		undo: async () => void (await apply([...done].reverse().map((id) => ({ ...was.get(id), id })), true)),
		redo: async () => void (await apply(done.map((id) => ({ ...want.get(id), id })), true))
	}, into);
	return done.length;
}

/** Give a task a status of its list's, by id, or a category's first (`done`, `open`). */
export function setStatus(tk: Task, status: string): Promise<boolean> {
	const to = findList(tk.list)?.statuses.find((s) => s.id === status)?.category ?? status;
	return updateTask(tk.id, { status }, to === 'done' ? t('Complete Task') : !finished(to) && !isOpen(tk) ? t('Reopen Task') : t('Change Status'));
}

/** A task's icon and its colour, empty for none. */
export const setTaskIcon = (id: string, icon: string, icon_colour: string) =>
	updateTask(id, { icon: icon || null, icon_colour: icon_colour || null }, t('Change Task Icon'));

/** Delete a task and its subtasks; undoing brings them back where they were. */
export const deleteTask = (id: string, going?: () => void) => deleteTasks([id], going);

/** Delete tasks with their subtasks in one request, one undo step. Undoing brings them back in
    one request too, last first, each before the task it was before. `going` is called once the
    delete goes ahead, after a wall display's question (`history.mayDelete`) and before the
    request: what the view does after a delete (selecting the next) waits for it, so a Cancel
    leaves it as it was. */
export async function deleteTasks(ids: string[], going?: () => void): Promise<void> {
	const into = history.into;
	const gone: { id: string; list: string; saved: Record<string, unknown>[]; before: string | null }[] = [];
	const index = taskIndex();
	const covered = new Set<string>();
	for (const id of ids) {
		const tk = index.find(id);
		if (!tk || covered.has(id)) continue; // goes with one before it
		const under = index.subtree(id);
		for (const x of under) covered.add(x.id);
		gone.push({ id, list: tk.list, saved: under.map(backDoc), before: index.place(id)?.before ?? null });
	}
	if (!gone.length) return;
	if (!(await history.mayDelete(gone.length > 1 ? gone.length : (findTask(gone[0].id)?.title || 1)))) return;
	going?.();
	const remove = async (quiet: boolean) => !!(await call('DELETE', '/api/tasks', gone.map((g) => g.id), quiet));
	const done = await remove(false);
	await loadTasks();
	if (!done) return;
	const restore = async () => {
		const back = new Set<string>();
		const docs: Record<string, unknown>[] = [];
		const there = taskIndex();
		for (const g of [...gone].reverse()) {
			const anchor = g.before && (there.find(g.before) || back.has(g.before)) ? g.before : null;
			for (const doc of g.saved) docs.push({ ...doc, list: g.list, before: anchor });
			back.add(g.id);
		}
		await call('POST', '/api/tasks', docs, true);
		await loadTasks();
	};
	history.push({
		name: gone.length > 1 || gone[0].saved.length > 1 ? t('Delete Tasks') : t('Delete Task'),
		deletes: true,
		undo: restore,
		redo: async () => {
			await remove(true);
			await loadTasks();
		}
	}, into);
}

/** Whether Run can do it: its workflow, unless that's missing, or else sending it to its agent. */
export const canRun = (tk: Task | undefined): boolean => !!tk && (tk.run?.workflow ? !tk.target?.missing : !!tk.assignee?.startsWith('agent:'));

/** Run the workflow that does it. A run isn't an undo step. */
export async function runTask(id: string): Promise<void> {
	const tk = findTask(id);
	const res = await call<{ run: string | null } & KeptError>('POST', `${taskUrl(id)}/run`);
	if (res && !res.run) report('error', rpt("“{name}” couldn't run: {error}", { name: tk?.title ?? id, error: errorText(res, rpt.engine) }));
}

// ── Following changes ────────────────────────────────────────────────────────

let pending: ReturnType<typeof setTimeout> | undefined;

onDataChange((c) => {
	if (!tasks.loaded || (c.what !== 'tasks' && c.what !== '*' && c.what !== 'workflow')) return;
	// A workflow saved or deleted changes what a task's Run button runs.
	clearTimeout(pending);
	pending = setTimeout(() => void loadTasks(), 150);
});

/** Drags of tasks, between rows, lists and board columns. */
export const TASK_DRAG_TYPE = 'application/x-jig-task';

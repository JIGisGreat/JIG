/* The status editor's draft (docs/editors/tasks.md#statuses): a list's statuses a category at a
   time, changed in the dialog and kept with Done as one request and one undo step, a deleted
   status's tasks going where the user said. */

import { history } from '#lib/app/undo.svelte.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { CATEGORIES, inPlaces, statusKey, type Category, type TaskStatus } from './status-sets.ts';
import { madeName, statusView } from './statuses.ts';
import { call, findList, listUrl, loadTasks, tasks, type TaskListInfo } from './tasks.svelte.ts';

export interface DraftStatus {
	/** The row's own, for keyed blocks and drags. */
	key: number;
	/** None for one added here: the engine gives it one from its name. */
	id?: string;
	name: string;
	icon: string;
	colour: string;
	category: Category;
	/** The ids of the list's statuses whose tasks go to it: its own, and those deleted into it. */
	from: string[];
	/** The default set's: the name shown, translated, and the one it's kept with while it's left
	    so (`madeName`), so a list's own set isn't saved in the interface's language. */
	given?: { shown: string; name: string };
}

let rows_made = 0;

export class StatusDraft {
	rows = $state<DraftStatus[]>([]);
	/** The default set as it is, kept as the list having none of its own. */
	defaulted = $state(false);
	/** The categories of the set taken, the places `inPlaces` keeps. */
	#slots: Category[] = [];
	readonly #start: string;
	readonly #counts = new Map<string, number>();

	constructor(readonly list: TaskListInfo) {
		for (const tk of list.tasks) this.#counts.set(tk.status, (this.#counts.get(tk.status) ?? 0) + 1);
		this.#take(list.statuses, list.own_statuses);
		this.#start = this.#saved();
	}

	#take(set: readonly TaskStatus[], own: boolean): void {
		const here = new Set(this.list.statuses.map((s) => s.id));
		this.#slots = set.map((s) => s.category);
		this.defaulted = !own;
		this.rows = set.map((s) => {
			const shown = statusView(s, own).label;
			return {
				key: rows_made++, id: s.id, name: shown, icon: s.icon ?? '', colour: s.colour ?? '',
				category: s.category, from: here.has(s.id) ? [s.id] : [], ...(own ? {} : { given: { shown, name: madeName(s) } })
			};
		});
	}

	group = (c: Category) => this.rows.filter((r) => r.category === c);

	/** How many of the list's tasks go to it. */
	count = (r: DraftStatus) => r.from.reduce((n, id) => n + (this.#counts.get(id) ?? 0), 0);

	/** The last of a category stays, so a move or Complete Task always has somewhere to go. */
	removable = (r: DraftStatus) => this.group(r.category).length > 1;

	add(category: Category): DraftStatus {
		const names = new Set(this.rows.map((r) => statusKey(r.name)));
		let name = newName('New Status');
		for (let n = 2; names.has(statusKey(name)); n++) name = newName('New Status {n}', { n });
		const row: DraftStatus = { key: rows_made++, name, icon: '', colour: '', category, from: [] };
		this.rows.push(row);
		this.defaulted = false;
		return this.rows[this.rows.length - 1];
	}

	change(r: DraftStatus, fields: Partial<Pick<DraftStatus, 'name' | 'icon' | 'colour'>>): void {
		Object.assign(r, fields);
		this.defaulted = false;
	}

	/** Delete one, its tasks going to `to`. */
	remove(r: DraftStatus, to?: DraftStatus): void {
		if (!this.removable(r)) return;
		if (to) to.from.push(...r.from);
		this.rows = this.rows.filter((x) => x.key !== r.key);
		this.defaulted = false;
	}

	/** Put one before another of its category, or last in it. */
	move(r: DraftStatus, before: DraftStatus | null): void {
		if (before?.key === r.key || (before && before.category !== r.category)) return;
		const rest = this.rows.filter((x) => x.key !== r.key);
		const group = rest.filter((x) => x.category === r.category);
		const at = before ? rest.indexOf(before) : rest.indexOf(group[group.length - 1]) + 1;
		rest.splice(at, 0, r);
		this.rows = rest;
		this.defaulted = false;
	}

	/** Move one a place within its category: by -1 up the list, by 1 down; at the end it stays (B92). */
	step(r: DraftStatus, by: 1 | -1): void {
		const group = this.group(r.category);
		const at = group.findIndex((x) => x.key === r.key);
		const to = at + by;
		if (at < 0 || to < 0 || to >= group.length) return;
		this.move(r, by < 0 ? group[to] : (group[to + 1] ?? null));
	}

	/** Copy From: another list's set, or the default set (null). Tasks of statuses it lacks take
	    the one of their name, else their category's first, as a move to another list does. */
	copy(from: TaskListInfo | null): void {
		this.#take(from ? from.statuses : tasks.default_statuses, !!from?.own_statuses);
	}

	/** A row's name as it's kept. */
	#name(r: DraftStatus): string {
		const name = r.name.trim();
		return r.given && name === r.given.shown ? r.given.name : name;
	}

	/** The set as it's kept, in the list's order. */
	set(): TaskStatus[] {
		const groups = Object.fromEntries(CATEGORIES.map((c) => [c, this.group(c)])) as Record<Category, DraftStatus[]>;
		return inPlaces(this.#slots, groups).map((r) => ({
			...(r.id ? { id: r.id } : {}), name: this.#name(r), icon: r.icon || undefined, colour: r.colour || undefined, category: r.category
		})) as TaskStatus[];
	}

	#saved = () => JSON.stringify(this.defaulted ? null : this.set());

	changed = $derived.by(() => this.#saved() !== this.#start);

	/** Why it can't be kept as it is: a name missing, used twice, or a category's word elsewhere. */
	issue = $derived.by((): string | null => {
		const seen = new Set<string>();
		for (const r of this.rows) {
			const key = statusKey(r.name.trim());
			if (!key) return t('Every status needs a name.');
			if (seen.has(key)) return t('Two statuses are named “{name}”.', { name: r.name.trim() });
			if ((CATEGORIES as readonly string[]).includes(key) && key !== r.category)
				return t('“{name}” is the name of a category, so it goes in that category.', { name: r.name.trim() });
			seen.add(key);
		}
		return null;
	});

	/** Keep it: one request, one undo step, which puts back the set and each task's status. */
	async save(): Promise<boolean> {
		const id = this.list.id;
		const before = findList(id);
		if (!before) return false;
		const old = before.own_statuses ? $state.snapshot(before.statuses) : null;
		const was = new Map(before.tasks.map((tk) => [tk.id, tk.status]));
		const moves: Record<string, string> = {};
		for (const r of this.rows) for (const from of r.from) if (from !== r.id) moves[from] = r.id ?? r.name.trim();
		const done = await call<TaskListInfo>('PATCH', listUrl(id), { statuses: this.defaulted ? null : this.set(), moves });
		if (!done) return false;
		await loadTasks();
		const now = done.own_statuses ? done.statuses : null;
		const moved = (findList(id)?.tasks ?? []).filter((tk) => was.has(tk.id) && was.get(tk.id) !== tk.status)
			.map((tk) => ({ id: tk.id, was: was.get(tk.id) as string, now: tk.status }));
		// Each task moved back or again with the set, in the one request: one change in its history.
		const apply = async (statuses: TaskStatus[] | null, task_moves: Record<string, string>) => {
			await call('PATCH', listUrl(id), { statuses, task_moves }, true);
			await loadTasks();
		};
		history.push({
			name: t('Edit Statuses'),
			undo: () => apply(old, Object.fromEntries(moved.map((m) => [m.id, m.was]))),
			redo: () => apply(now, Object.fromEntries(moved.map((m) => [m.id, m.now])))
		});
		return true;
	}
}

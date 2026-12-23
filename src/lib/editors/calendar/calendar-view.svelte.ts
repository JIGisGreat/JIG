/* One Calendar editor's state (docs/editors/calendar.md): the view and the days it shows, what's
   on them (asked of the engine for those days only), what's hidden, the selection, the card, and
   what acts on events and tasks. CalendarEditor.svelte makes one per area; its menus and keys are
   in `calendar-menus.ts`. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { locale } from '#lib/i18n/i18n.svelte.ts';
import { viewFor, setView } from '#lib/app/interface.svelte.ts';
import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { shows } from '#lib/app/project.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { first_weekday, iso_day } from '#lib/utils/calendar.ts';
import { deleteTask, findTask, setStatus, showTask, updateTask } from '#lib/editors/tasks/tasks.svelte.ts';
import {
	addDays, agenda, calendars, changeEvent, createEvent, dayOf, deleteEvent, findCalendar, onAgendaChange, rangeName, rangeOf, SCHEDULE_DAYS, searchEvents,
	shifted, showAutomation, stepped, updateEvent, wall,
	type AgendaItem, type CalendarDisplay, type CalendarEvent, type EventFields, type Span, type Which
} from './calendar.svelte.ts';
import { showEventPage } from './event-space.ts';
import { showContactPage } from '#lib/editors/contacts/contact-space.ts';

export interface CalendarSpace extends Record<string, unknown> {
	/** The day the view is around, `YYYY-MM-DD`; empty for today. */
	date: string;
	/** The item shown in the sidebar, by its key (`keyOf`), and what else is selected. */
	selected: string | null;
	picked?: string[];
	/** What's hidden here: calendars by id, task lists as `list:<id>`, and `automations`. */
	hidden: string[];
	query: string;
	/** The calendars (T) and the sidebar (N). */
	calendars: boolean;
	sidebar: boolean;
	all_projects?: boolean;
}

/** A new event being made: when, and where its card is. */
export interface Draft {
	start: string;
	end: string;
	all_day: boolean;
}

/** An area's Calendar editor state, made the first time. */
export const calendarSpace = (area: AreaLeaf) =>
	area_space<CalendarSpace>(area, 'calendar', () => ({
		date: '', selected: null, hidden: [], query: '', calendars: true, sidebar: false
	}));

export const keyOf = (i: AgendaItem): string =>
	i.kind === 'event' ? `e:${i.id}` : i.kind === 'task' ? `t:${i.id}` : i.kind === 'birthday' ? `b:${i.id}:${i.start}` : `a:${i.id}:${i.trigger}:${i.start}`;

/** When something is, in the user's zone: an all-day one from its first day to the day after its
    last. */
export function spanOf(i: AgendaItem): Span {
	const rank = { event: 0, birthday: 1, task: 2, automation: 3 }[i.kind];
	if (i.all_day) return { key: keyOf(i), from: wall(i.start), to: addDays(wall(i.end), 1), all_day: true, rank };
	const from = wall(i.start_at);
	const to = i.kind === 'event' ? wall(i.end_at) : from;
	return { key: keyOf(i), from, to, all_day: false, rank };
}

/** Whether it can be moved here: an event of a calendar that can be changed, or a task. */
export const movable = (i: AgendaItem) => i.kind === 'task' || (i.kind === 'event' && !findCalendar(i.calendar)?.read_only);

export class CalendarView {
	readonly #area: AreaLeaf;
	readonly #space: CalendarSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	get space(): CalendarSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = calendarSpace(area);
		this.pk = new Picking(this.#space, () => this.order);
	}

	readonly pk: Picking;

	// ── What's shown ────────────────────────────────────────────────────────

	display = $derived(viewFor(this.area).display as CalendarDisplay);
	weekends = $derived(viewFor(this.area).weekends !== false);
	day_count = $derived(Number(viewFor(this.area).days) || 4);
	first = $derived(first_weekday(locale()));
	day = $derived(dayOf(this.space.date));
	range = $derived(rangeOf(this.display, this.day, { first: this.first, days: this.day_count, weekends: this.weekends }));
	/** Schedule reaches further each time it's scrolled to its end. */
	more = $state(0);
	fetch_end = $derived(this.display === 'schedule' ? addDays(this.range.end, this.more * SCHEDULE_DAYS) : this.range.end);
	title = $derived(rangeName(this.display, this.range, this.day, locale()));

	/** The calendars listed: in the window's project, its own, unless All Projects is on. */
	scoped = $derived(calendars.list.filter((c) => shows(c.key, this.space.all_projects)));

	/** What the engine gave for the range, and whether it's been asked yet. */
	items = $state.raw<AgendaItem[]>([]);
	loaded = $state(false);
	#asked = 0;

	shown = $derived(this.items.filter((i) => this.visible(i)));
	spans = $derived(this.shown.map(spanOf));
	/** Search's results as agenda items, found whenever they are. */
	results = $derived.by(() => this.found?.map((e): AgendaItem => ({ kind: 'event', ...e })) ?? null);
	by_key = $derived(new Map([...(this.results ?? []), ...this.shown].map((i) => [keyOf(i), i])));
	/** What A selects and Shift+click runs through: what's shown, by when it starts. */
	order = $derived(this.shown.map(keyOf));
	selected = $derived(this.space.selected ? this.by_key.get(this.space.selected) : undefined);
	chosen = $derived.by(() => this.pk.chosen.flatMap((k) => this.by_key.get(k) ?? []));

	/** Search's results, once the engine answers. */
	found = $state.raw<CalendarEvent[] | null>(null);

	/** The card: an item's (its key) or a new event's, and where it's drawn. */
	card = $state<{ key: string | null; draft: Draft | null; x: number; y: number } | null>(null);
	/** A repeating event's change waiting for This, Following or All. */
	asking = $state<{ verb: 'change' | 'delete'; resolve: (w: Which | null) => void } | null>(null);
	/** The calendar whose Icon dialog is open, or whose name is being typed. */
	icon_for = $state<string | null>(null);
	renaming = $state<string | null>(null);
	/** A clock for the line at now and Today, moved on by the editor while it's open. */
	now = $state(new Date());

	visible(i: AgendaItem): boolean {
		const hidden = this.space.hidden;
		if (i.kind === 'event') return !hidden.includes(i.calendar) && this.scoped.some((c) => c.id === i.calendar);
		if (i.kind === 'task') return !hidden.includes(`list:${i.list}`);
		if (i.kind === 'birthday') return !hidden.includes('birthdays');
		return !hidden.includes('automations');
	}

	/** Ask the engine for what's on the days shown (the editor calls this when they change). */
	async load(): Promise<void> {
		const n = ++this.#asked;
		const got = await agenda(iso_day(this.range.start), iso_day(addDays(this.fetch_end, -1)));
		if (n !== this.#asked || !got) return;
		this.items = got;
		this.loaded = true;
	}

	/** Follow changes to what's shown, a moment after the last. */
	follow(): () => void {
		let pending: ReturnType<typeof setTimeout> | undefined;
		const off = onAgendaChange(() => {
			clearTimeout(pending);
			pending = setTimeout(() => {
				void this.load();
				if (this.space.query.trim()) void this.search();
			}, 150);
		});
		return () => {
			clearTimeout(pending);
			off();
		};
	}

	async search(): Promise<void> {
		const text = this.space.query.trim();
		if (!text) return void (this.found = null);
		const ids = this.scoped.filter((c) => !this.space.hidden.includes(c.id)).map((c) => c.id);
		const got = ids.length ? await searchEvents(text, ids) : [];
		if (this.space.query.trim() === text) this.found = got;
	}

	// ── Going places ────────────────────────────────────────────────────────

	/** Going elsewhere, or to another display, closes the card: what it was put beside has moved. */
	goTo(day: Date): void {
		this.space.date = iso_day(day);
		this.more = 0;
		this.card = null;
	}

	today = () => this.goTo(new Date());
	step = (by: number) => this.goTo(stepped(this.display, this.day, by, this.day_count));

	setDisplay(display: CalendarDisplay, day?: Date): void {
		this.card = null;
		if (day) this.goTo(day);
		setView(this.area, 'display', display);
	}

	toggleHidden(id: string): void {
		const h = this.space.hidden;
		this.space.hidden = h.includes(id) ? h.filter((x) => x !== id) : [...h, id];
	}

	click(e: MouseEvent, key: string): void {
		this.pk.click(e, key);
	}

	// ── Making and changing ─────────────────────────────────────────────────

	/** Ask which of a repeating event's occurrences, unless it isn't one: undefined for an event of
	    its own, null when the question was cancelled. */
	which(items: AgendaItem[], verb: 'change' | 'delete'): Promise<Which | null | undefined> {
		if (!items.some((i) => i.kind === 'event' && i.event)) return Promise.resolve(undefined);
		return new Promise((resolve) => (this.asking = { verb, resolve }));
	}

	/** Open the card for a new event, at the pointer. */
	draft(d: Draft, x: number, y: number): void {
		this.card = { key: null, draft: d, x, y };
	}

	/** A new event from the card (or C: the next hour today); with More Options, shown in the
	    sidebar. */
	async make(fields: EventFields, more = false): Promise<void> {
		this.card = null;
		const made = await createEvent({ title: '', ...fields });
		if (!made) return;
		await this.load();
		const key = `e:${made.id}`;
		this.pk.choose([key], key);
		if (more) void showEventPage(made.id);
	}

	/** C: a new event at the next hour of the day shown, an hour long, its card in the middle. */
	quickNew(x: number, y: number): void {
		const at = new Date(this.day);
		const now = new Date();
		at.setHours(iso_day(this.day) === iso_day(now) ? Math.min(23, now.getHours() + 1) : 9);
		const start = `${iso_day(at)}T${String(at.getHours()).padStart(2, '0')}:00`;
		this.draft({ start, end: shifted(start, 60), all_day: false }, x, y);
	}

	/** Move what's selected (with `key`, the one dragged) by `minutes`, or with `resize` change
	    only their ends: one undo step. */
	async moveBy(key: string, minutes: number, resize = false): Promise<void> {
		if (!minutes) return;
		const items = (this.pk.marked.has(key) ? this.chosen : [this.by_key.get(key)!]).filter((i) => i && movable(i));
		if (!items.length) return;
		const which = await this.which(items, 'change');
		if (which === null) return;
		const name = resize ? t('Change Event Time') : items.length > 1 ? t('Move Events') : items[0].kind === 'task' ? t('Change Due Date') : t('Move Event');
		await history.together(name, () => Promise.all(items.map((i) => this.#shift(i, minutes, resize, which))));
		await this.load();
	}

	async #shift(i: AgendaItem, minutes: number, resize: boolean, which: Which | undefined): Promise<unknown> {
		if (i.kind === 'task') return updateTask(i.id, { due: shifted(i.start, i.all_day ? Math.round(minutes / 1440) * 1440 : minutes) }, t('Change Due Date'));
		if (i.kind !== 'event') return;
		const by = i.all_day ? Math.round(minutes / 1440) * 1440 : minutes;
		const end = shifted(i.end, by);
		if (resize) {
			if (end < i.start || (!i.all_day && end === i.start)) return;
			return updateEvent(i.id, { end }, i.event ? which : undefined, t('Change Event Time'));
		}
		return updateEvent(i.id, { start: shifted(i.start, by), end }, i.event ? which : undefined, t('Move Event'));
	}

	/** Change an event's fields from the sidebar or the card, keeping it selected under the id
	    it has after (`changeEvent`). */
	async change(e: CalendarEvent, fields: EventFields, name: string): Promise<void> {
		const next = await changeEvent(e, fields, name, (verb) => this.which([{ kind: 'event', ...e }], verb) as Promise<Which | null>);
		if (next) await this.load();
		if (next && next !== e.id && this.space.selected === `e:${e.id}`) this.pk.choose([`e:${next}`], `e:${next}`);
	}

	/** Delete what's selected: events (asking which, once, for repeating ones) and tasks. */
	async remove(items: AgendaItem[] = this.chosen): Promise<void> {
		const gone = items.filter(movable);
		if (!gone.length || !(await history.mayDelete(gone.length > 1 ? gone.length : gone[0].title || 1))) return;
		const which = await this.which(gone, 'delete');
		if (which === null) return;
		this.card = null;
		const name = gone.length > 1 ? t('Delete Events') : gone[0].kind === 'task' ? t('Delete Task') : t('Delete Event');
		await history.together(name, () =>
			Promise.all(gone.map((i) => (i.kind === 'task' ? deleteTask(i.id) : i.kind === 'event' ? deleteEvent(i, i.event ? which : undefined) : null)))
		);
		await this.load();
	}

	/** A task's check box: done, or open again. */
	async toggleTask(id: string): Promise<void> {
		const tk = findTask(id);
		if (!tk) return;
		await setStatus(tk, tk.category === 'done' || tk.category === 'cancelled' ? 'open' : 'done');
		await this.load();
	}

	/** The card's Show in Sidebar: an event selected, in the sidebar. */
	edit(i: AgendaItem): void {
		this.card = null;
		this.pk.choose([keyOf(i)], keyOf(i));
		this.space.sidebar = true;
	}

	/** Double-click: an event in an Event editor, a task in a Task editor, an automation in its
	    editor, a birthday's contact in a Contact editor (docs/editors/event.md#opening-it). */
	open(i: AgendaItem): void {
		this.card = null;
		if (i.kind === 'event') {
			this.pk.choose([keyOf(i)], keyOf(i));
			void showEventPage(i.id);
		} else if (i.kind === 'task') void showTask(i.id);
		else if (i.kind === 'automation') void showAutomation(i.id);
		else void showContactPage(i.id);
	}

	/** Days from the first shown that have something on them, for Schedule and search. */
	scheduleDays = $derived.by(() => {
		const out = new Map<string, AgendaItem[]>();
		const lo = iso_day(this.range.start);
		for (const i of this.shown) {
			const s = spanOf(i);
			const last = addDays(new Date(s.to.getTime() - (s.to > s.from ? 1 : 0)), 0);
			for (let d = new Date(s.from.getFullYear(), s.from.getMonth(), s.from.getDate()); d <= last; d = addDays(d, 1)) {
				const k = iso_day(d);
				if (k < lo || d >= this.fetch_end) continue;
				if (!out.has(k)) out.set(k, []);
				out.get(k)!.push(i);
			}
		}
		return [...out].sort(([a], [b]) => (a < b ? -1 : 1));
	});
}

/** Open's name for an item: the editor it opens in, as every editor names it. */
export function openLabel(i: AgendaItem | undefined): string {
	if (i?.kind === 'task') return t('Open in Task Editor');
	if (i?.kind === 'automation') return t('Open in Automations Editor');
	if (i?.kind === 'birthday') return t('Open in Contact Editor');
	return t('Open in Event Editor');
}

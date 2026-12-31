/* Calendars and their events (docs/communication/calendar/README.md), as the engine has them: shared by
   every Calendar editor, and followed through `changed` announcements, so a workflow, an agent or
   another tab changing one shows at once. Changes made here are undo steps
   (docs/editors/window/saving-and-undo.md#undo): an event's change is undone by putting its
   iCalendar back as it was (Update Event's `previous`), a delete by making it again from the
   iCalendar it returned. */

import { engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { message, type EngineMessage } from '#lib/app/errors.ts';
import { space } from '#lib/app/layout.svelte.ts';
import { editorAreas } from '#lib/app/open-editor.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { deleteSyncedFirst } from '#lib/app/unsent.svelte.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import type { TaskLink } from '#lib/editors/tasks/tasks.svelte.ts';
import { iso_day } from '#lib/utils/calendar.ts';
import { shifted } from './dates.ts';
export * from './dates.ts';

export interface CalendarInfo {
	id: string;
	key: string;
	name: string;
	colour?: string;
	icon?: string;
	kind: 'local' | 'account' | 'subscribed';
	/** Its kind's name, "Local", "Account" or "Subscribed". */
	label: string;
	read_only: boolean;
	url?: string;
	/** An account's calendar: the account's id and name, and deletions still to send. */
	account?: string;
	account_name?: string;
	unsent?: number;
	refresh?: number;
	reminders: number[];
	remind_here: boolean;
	error?: string;
	error_said?: EngineMessage | null;
	fetched?: number;
}

export interface EventChange {
	at: number;
	by?: { kind: string; text?: string };
	text: string;
	/** `text` as its message (docs/architecture/i18n/engine.md#the-engines-messages). */
	said?: EngineMessage;
}

/** An event, or one occurrence of a repeating event, as the engine gives them. */
export interface CalendarEvent {
	id: string;
	calendar: string;
	uid: string;
	title: string;
	description: string;
	location: string;
	/** Wall-clock times in its own zone, or days for an all-day one (End its last day). */
	start: string;
	end: string;
	all_day: boolean;
	zone: string;
	/** When it starts and ends in the user's zone, with the offset. */
	start_at: string;
	end_at: string;
	repeat: string | null;
	reminders: number[];
	busy: boolean;
	status: 'confirmed' | 'tentative' | 'cancelled';
	url: string;
	attendees: { email: string; name?: string; status?: string }[];
	organizer: { email: string; name?: string } | null;
	repeating: boolean;
	/** In an account's calendar, a change made in JIG not yet sent to its server. */
	not_synced?: boolean;
	links: TaskLink[];
	history: EventChange[];
	created?: number;
	updated?: number;
	/** An occurrence's event, and when it was first planned. */
	event?: string;
	planned?: string;
}

/** Something on the agenda: an event, a task due, an automation's upcoming run, or a contact's
    birthday (docs/communication/contacts.md#contacts). */
export type AgendaItem =
	| ({ kind: 'event' } & CalendarEvent)
	| { kind: 'task'; id: string; title: string; start: string; end: string; all_day: boolean; start_at: string; list: string; status_name: string; done: boolean }
	| { kind: 'automation'; id: string; trigger: string; title: string; start: string; end: string; all_day: false; start_at: string }
	| { kind: 'birthday'; id: string; title: string; start: string; end: string; all_day: true; address_book: string; age?: number };

export type Which = 'this' | 'following' | 'all';

/** A run an automation's Calendar event trigger started for an event, as its runs keep it. */
export interface EventRun {
	run?: string;
	at: number;
	status: string;
	trigger: string;
	/** The occurrence it ran for. */
	event: string;
	error?: string;
	error_said?: EngineMessage | null;
	duration_ms?: number;
	automation: { id: string; name: string };
}

export const calendars = $state<{ list: CalendarInfo[]; loaded: boolean }>({ list: [], loaded: false });

export const findCalendar = (id: string | null | undefined) => calendars.list.find((c) => c.id === id);

/** A calendar's colour as CSS. */
export const calendarColour = (c: CalendarInfo | undefined) => c?.colour ?? 'var(--colour-accent)';

/** The calendars new events can go in. */
export const writable = () => calendars.list.filter((c) => !c.read_only);

// ── Loading ──────────────────────────────────────────────────────────────────

let loading: Promise<void> | null = null;

export function loadCalendars(): Promise<void> {
	loading ??= (async () => {
		try {
			const res = await fetch('/api/calendars');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			calendars.list = (await res.json()).calendars;
		} catch (e) {
			report('error', rpt("Couldn't load the calendars: {error}", { error: message(e) }));
		} finally {
			calendars.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

/** Everything dated from `start` to `end` (days, the last included), as the agenda gives it:
    repeating events' occurrences worked out by the engine for those days only. */
export async function agenda(start: string, end: string): Promise<AgendaItem[] | null> {
	const q = new URLSearchParams({ start, end });
	return (await engineCall<{ items: AgendaItem[] }>('GET', `/api/agenda?${q}`, undefined, { quiet: true }))?.items ?? null;
}

/** Events with `text` in their title, location or description, whenever they are. */
export async function searchEvents(text: string, ids: string[]): Promise<CalendarEvent[]> {
	const q = new URLSearchParams({ search: text, calendars: ids.join(',') });
	return (await engineCall<{ events: CalendarEvent[] }>('GET', `/api/calendar-events?${q}`, undefined, { quiet: true }))?.events ?? [];
}

/** Events with one of `addresses` as organizer or attendee from `start` to `end` (days, the last
    included, or times), repeating ones as each occurrence, or only their first or last: a
    contact's Activity (docs/editors/contact.md). */
export async function eventsWith(addresses: string[], start: string, end: string, occurrences: 'all' | 'first' | 'last' = 'all'): Promise<CalendarEvent[] | null> {
	const q = new URLSearchParams({ attendee: addresses.join(','), start, end, occurrences });
	return (await engineCall<{ events: CalendarEvent[] }>('GET', `/api/calendar-events?${q}`, undefined, { quiet: true }))?.events ?? null;
}

/** A request to the engine, its error reported unless `quiet` (an undo step's, which rethrows). */
const call = <T>(method: string, path: string, body?: unknown, quiet = false) =>
	engineCall<T>(method, path, body, { quiet, rethrow: quiet, record: 'calendars' });

const calendarUrl = (id: string) => `/api/calendars/${encodeURIComponent(id)}`;
const eventUrl = (id: string, which?: Which) => `/api/calendar-events/${encodeURIComponent(id)}${which ? `?which=${which}` : ''}`;

// ── Calendars ────────────────────────────────────────────────────────────────

export type CalendarFields = Partial<Pick<CalendarInfo, 'name' | 'colour' | 'url' | 'refresh' | 'reminders' | 'remind_here'>> & { icon?: string | null };

/** A new calendar: local, subscribed (`kind`, `url`) or an account's (`account` too), the last
    two fetched first. Undoing deletes it. */
export async function createCalendar(doc: CalendarFields & { kind?: CalendarInfo['kind']; account?: string } = {}): Promise<CalendarInfo | null> {
	const made = await call<CalendarInfo>('POST', '/api/calendars', { name: newName('Calendar'), ...doc });
	if (!made) return null;
	await loadCalendars();
	const { id, name, colour, icon, kind, url, refresh, reminders, remind_here, account } = made;
	history.push({
		name: t('New Calendar'),
		undo: async () => {
			await call('DELETE', calendarUrl(id), undefined, true);
			await loadCalendars();
		},
		redo: async () => {
			await call('POST', '/api/calendars', { id, name, colour, icon, kind, url, refresh, reminders, remind_here, account }, true);
			await loadCalendars();
		}
	});
	return made;
}

/** Change a calendar's settings, as one undo step `name`. */
export async function updateCalendar(id: string, changes: CalendarFields, name: string): Promise<void> {
	const c = findCalendar(id);
	if (!c) return;
	const keys = Object.keys(changes) as (keyof CalendarFields)[];
	const old = Object.fromEntries(keys.map((k) => [k, $state.snapshot(c[k]) ?? null]));
	if (keys.every((k) => JSON.stringify(changes[k] ?? null) === JSON.stringify(old[k]))) return;
	if (!(await call('PATCH', calendarUrl(id), changes))) return;
	await loadCalendars();
	const apply = async (v: Record<string, unknown>) => {
		await call('PATCH', calendarUrl(id), v, true);
		await loadCalendars();
	};
	history.push({ name, undo: () => apply(old), redo: () => apply(changes) });
}

/** Delete a calendar and its events; an account's is only left out of JIG. Undoing makes it again
    with its id: a local one's events come back with it, with their links and history; a
    subscribed or an account's one's are fetched again. An account's changes not yet sent go
    first, or it asks before they're lost. */
export async function deleteCalendar(id: string): Promise<void> {
	const c = findCalendar(id);
	if (!c || !(await history.mayDelete(c.name))) return;
	// An account's calendar comes back from its server, as a subscribed one's from its address.
	const ics = c.kind !== 'local' ? '' : await (await fetch(`${calendarUrl(id)}/ics`)).text().catch(() => '');
	const { name, colour, icon, kind, url, refresh, reminders, remind_here, account } = $state.snapshot(c) as CalendarInfo;
	if (!(await deleteSyncedFirst(calendarUrl(id), name, 'calendars'))) return;
	await loadCalendars();
	history.push({
		name: t('Delete Calendar'),
		deletes: true,
		undo: async () => {
			// The engine brings a local calendar's events back with it; only when it no longer has
			// them (it has restarted since) are they imported from the text read before, within the
			// limits an import has, without their links and history. Either way, a failure fails the undo, which says it.
			const made = await call<{ events?: number }>('POST', '/api/calendars', { id, name, colour, icon, kind, url, refresh, reminders, remind_here, account }, true);
			if (made && !made.events && ics.includes('BEGIN:VEVENT')) {
				try {
					await call('POST', `${calendarUrl(id)}/import`, { text: ics }, true);
				} catch (e) {
					// Gone again, so the step can be undone another time.
					await call('DELETE', calendarUrl(id), undefined, true);
					throw e;
				}
			}
			await loadCalendars();
		},
		redo: async () => {
			await call('DELETE', calendarUrl(id), undefined, true);
			await loadCalendars();
		}
	});
}

/** Fetch a subscribed calendar now, or sync an account's both ways. Not an undo step: it changes
    nothing of the user's. */
export async function syncCalendar(id: string, quiet = false): Promise<void> {
	const done = await call<{ unchanged?: boolean; added?: number; changed?: number; removed?: number }>('POST', `${calendarUrl(id)}/sync`, undefined, quiet);
	if (done) await loadCalendars();
}

// ── Events ───────────────────────────────────────────────────────────────────

export type EventFields = Partial<Pick<CalendarEvent, 'title' | 'description' | 'location' | 'start' | 'end' | 'all_day' | 'zone' | 'repeat' | 'reminders' | 'busy' | 'status' | 'url' | 'calendar' | 'links'>>;

/** A new event; undoing deletes it, and redoing puts it back from its iCalendar with its id. */
export async function createEvent(doc: EventFields, name = t('New Event')): Promise<CalendarEvent | null> {
	const into = history.into;
	const made = await call<CalendarEvent>('POST', '/api/calendar-events', doc);
	if (!made) return null;
	let ics = '';
	history.push({
		name,
		undo: async () => {
			ics = (await call<{ ics: string }>('DELETE', eventUrl(made.id, 'all'), undefined, true))?.ics ?? ics;
		},
		redo: async () => void (await call('POST', '/api/calendar-events', { id: made.id, calendar: made.calendar, ics, links: made.links }, true))
	}, into);
	return made;
}

/** A new event in the next hour, an hour long, in `into` or the first calendar that takes
    changes: an Event editor's New and File › Add › Event. */
export function newEvent(into: string | undefined = writable()[0]?.id): Promise<CalendarEvent | null> {
	const at = new Date();
	const start = `${iso_day(at)}T${String(Math.min(23, at.getHours() + 1)).padStart(2, '0')}:00`;
	return createEvent({ title: newName('Event'), start, end: shifted(start, 60), ...(into ? { calendar: into } : {}) });
}

type Changed = CalendarEvent & { previous: { id: string; calendar: string; ics: string } };

/** Change an event, or for an occurrence of a repeating one `which` of them, as one undo step.
    Undoing puts the event's iCalendar back as it was, with its calendar and links, and deletes
    the event a split made (This and Following). */
export async function updateEvent(id: string, changes: EventFields, which: Which | undefined, name: string, links?: TaskLink[]): Promise<CalendarEvent | null> {
	const into = history.into;
	const send = async (quiet: boolean) => {
		const res = await call<Changed>('PATCH', eventUrl(id, which), changes, quiet);
		// A split's later part is an event of its own, not an occurrence of the first.
		return res && { res, made: !res.event && res.id !== res.previous.id ? res.id : null };
	};
	let got = await send(false);
	if (!got) return null;
	const { previous } = got.res;
	const first = got.res;
	history.push({
		name,
		undo: async () => {
			const back = { ics: previous.ics, calendar: previous.calendar, ...(links ? { links } : {}) };
			await call('PATCH', eventUrl(previous.id), back, true);
			if (got?.made) await call('DELETE', eventUrl(got.made, 'all'), undefined, true);
		},
		redo: async () => void (got = await send(true))
	}, into);
	return first;
}

/** Change an event's fields from a sidebar, a card or the Event editor: a repeating event's
    occurrence asks which (`ask`), its rule and calendar change all of them. Returns the id it has
    now, an occurrence's event or another event's after a split, or one that now repeats as its
    first occurrence; null when nothing changed. */
export async function changeEvent(e: CalendarEvent, fields: EventFields, name: string, ask: (verb: 'change') => Promise<Which | null>): Promise<string | null> {
	const all = 'repeat' in fields || 'calendar' in fields;
	const which = e.event ? (all ? 'all' : await ask('change')) : undefined;
	if (which === null) return null;
	const done = await updateEvent(e.id, fields, which, name, 'links' in fields ? e.links : undefined);
	if (!done) return null;
	return done.repeating && !done.event ? `${done.id}@${done.start}` : done.id;
}

/** One event, or an occurrence by its id (`<id>@<planned start>`), with the runs its automations'
    Calendar event triggers started; null when it's gone. */
export async function getEvent(id: string): Promise<(CalendarEvent & { runs: EventRun[] }) | null> {
	return engineCall('GET', eventUrl(id), undefined, { quiet: true });
}

/** A repeating event's occurrences from `start` to `end` (days, the last included). */
export async function occurrencesOf(id: string, start: string, end: string): Promise<CalendarEvent[]> {
	const q = new URLSearchParams({ event: id, start, end });
	return (await engineCall<{ events: CalendarEvent[] }>('GET', `/api/calendar-events?${q}`, undefined, { quiet: true }))?.events ?? [];
}

/** An event's description as the engine's sandboxed page, for HTML (docs/editors/event.md). */
export const descriptionPage = (id: string, pictures: boolean) => `${eventUrl(id)}/page${pictures ? '?pictures=true' : ''}`;

/** Whether a description is HTML, as Outlook and Google send, rather than text or Markdown. */
export const isHtml = (text: string) => /<\/?(?:p|div|br|b|i|u|a|span|ul|ol|li|table|html|body|strong|em|h[1-6])\b[^>]*>/i.test(text);

/** Delete an event, or for an occurrence `which` of them, as one undo step: undoing makes a
    deleted event again from its iCalendar, or puts back the event an occurrence was taken from. */
export async function deleteEvent(e: CalendarEvent, which: Which | undefined): Promise<boolean> {
	const into = history.into;
	if (!(await history.mayDelete(e.title || 1))) return false;
	const gone = await call<CalendarEvent & { ics: string; which: Which }>('DELETE', eventUrl(e.id, which));
	if (!gone) return false;
	const master = e.event ?? e.id;
	history.push({
		name: t('Delete Event'),
		deletes: true,
		undo: async () => {
			if (gone.which === 'all') await call('POST', '/api/calendar-events', { id: master, calendar: e.calendar, ics: gone.ics, links: e.links }, true);
			else await call('PATCH', eventUrl(master), { ics: gone.ics }, true);
		},
		redo: async () => void (await call('DELETE', eventUrl(e.id, which), undefined, true))
	}, into);
	return true;
}

/** Show an automation in an Automations editor (an automation's run double-clicked). */
export async function showAutomation(id: string): Promise<void> {
	for (const a of await editorAreas('automations')) space<{ selected: string | null }>(a, 'automations', () => ({ selected: null })).selected = id;
}

// ── Following changes ────────────────────────────────────────────────────────

/** Calls `fn` when what an agenda shows may have changed: events, calendars, tasks or
    automations, or anything after reconnecting. */
export function onAgendaChange(fn: () => void): () => void {
	return onDataChange((c) => {
		if (['calendars', 'calendar_events', 'tasks', 'automations', '*', 'reset'].includes(c.what)) fn();
	});
}

onDataChange((c) => {
	if (calendars.loaded && (c.what === 'calendars' || c.what === '*' || c.what === 'reset')) void loadCalendars();
});

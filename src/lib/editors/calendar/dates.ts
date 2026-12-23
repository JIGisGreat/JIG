/* The Calendar editor's dates (docs/editors/calendar.md): the days a view shows, stepping through
   them, wall-clock times moved by minutes, and where things go: timed ones side by side as Google
   Calendar lays them out, all-day ones in lanes. Plain functions, tested without the page
   (`dates.test.ts`); days are local midnights, times wall-clock text (`2026-11-09T09:00`). */

import { iso_day, parse_day } from '#lib/utils/calendar.ts';

export type CalendarDisplay = 'day' | 'week' | 'days' | 'month' | 'schedule';

/** The days a view shows: from `start` to `end` (the day after its last), and the days drawn,
    without the weekend's when it's hidden. */
export interface Range {
	start: Date;
	end: Date;
	days: Date[];
}

/** How far Schedule reaches at first, and each time it's scrolled to its end. */
export const SCHEDULE_DAYS = 28;
const DAY_MS = 86_400_000;

export const addDays = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
export const sameDay = (a: Date, b: Date) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
export const weekend = (d: Date) => d.getDay() === 0 || d.getDay() === 6;

/** The first day of `d`'s week, weeks starting on `first` (0 for Sunday). */
export const weekStart = (d: Date, first: number) => addDays(d, -((d.getDay() - first + 7) % 7));

/** Whole days from `a` to `b`, by the calendar rather than hours (a clock change is still a day). */
export const daysBetween = (a: Date, b: Date) =>
	Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / DAY_MS);

export interface RangeOptions {
	/** The week's first day, 0 for Sunday. */
	first: number;
	/** Days' count (2 to 7). */
	days: number;
	weekends: boolean;
}

/** The days `display` shows around `day`. */
export function rangeOf(display: CalendarDisplay, day: Date, o: RangeOptions): Range {
	let start: Date, end: Date;
	if (display === 'day') [start, end] = [day, addDays(day, 1)];
	else if (display === 'week') {
		start = weekStart(day, o.first);
		end = addDays(start, 7);
	} else if (display === 'days') [start, end] = [day, addDays(day, Math.min(7, Math.max(2, o.days)))];
	else if (display === 'month') {
		start = weekStart(new Date(day.getFullYear(), day.getMonth(), 1), o.first);
		const last = new Date(day.getFullYear(), day.getMonth() + 1, 0);
		end = addDays(weekStart(last, o.first), 7);
	} else [start, end] = [day, addDays(day, SCHEDULE_DAYS)];
	const days: Date[] = [];
	for (let d = start; d < end; d = addDays(d, 1)) if (o.weekends || display === 'day' || display === 'schedule' || !weekend(d)) days.push(d);
	return { start, end, days };
}

/** The day `by` ranges on (−1 the previous): a day, a week, the days' count, or a month. */
export function stepped(display: CalendarDisplay, day: Date, by: number, days: number): Date {
	if (display === 'month') {
		const d = new Date(day.getFullYear(), day.getMonth() + by, 1);
		const last = new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
		return new Date(d.getFullYear(), d.getMonth(), Math.min(day.getDate(), last));
	}
	const n = display === 'day' ? 1 : display === 'week' ? 7 : display === 'days' ? Math.min(7, Math.max(2, days)) : SCHEDULE_DAYS;
	return addDays(day, by * n);
}

/** The range's name: "November 2026", "9–15 November 2026", or a day's date. */
export function rangeName(display: CalendarDisplay, r: Range, day: Date, locale: string): string {
	if (display === 'month') return day.toLocaleDateString(locale, { month: 'long', year: 'numeric' });
	const f = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'long', year: 'numeric' });
	const last = addDays(r.end, -1);
	if (display === 'day' || sameDay(r.start, last)) return f.format(r.start);
	return f.formatRange(r.start, last);
}

// ── Wall-clock times ─────────────────────────────────────────────────────────

const pad2 = (n: number) => String(n).padStart(2, '0');

/** A wall-clock text's day and time as a local Date, its offset left off: `2026-11-09T09:00`, or a
    day at midnight. */
export function wall(text: string): Date {
	const m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/.exec(text);
	if (!m) return new Date(NaN);
	return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4] ?? 0), Number(m[5] ?? 0));
}

/** An occurrence's planned start from its id (`<event>@<planned start>`), or null for an event's
    own id: a UID may hold `@` itself (`abc@google.com`), so only a date or time after the last one
    counts, as the engine's `split_id` reads it. */
export function occurrenceStart(id: string): string | null {
	const at = id.lastIndexOf('@');
	const tail = id.slice(at + 1);
	return at > 0 && /^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?)?$/.test(tail) ? tail : null;
}

/** A Date's wall-clock time as text, `2026-11-09T09:00`. */
export const wallText = (d: Date) => `${iso_day(d)}T${pad2(d.getHours())}:${pad2(d.getMinutes())}`;

/** Wall-clock text moved by `minutes`, counted on the clock face (a clock change doesn't move it
    an hour more); a day alone moves by whole days. */
export function shifted(text: string, minutes: number): string {
	const m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/.exec(text);
	if (!m) return text;
	if (m[4] === undefined) {
		const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]) + Math.round(minutes / 1440)));
		return `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}`;
	}
	const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5]) + minutes));
	return `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}T${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())}`;
}

/** Minutes from `a` to `b` on the clock face, both wall-clock texts. */
export function minutesBetween(a: string, b: string): number {
	const at = (t: string) => {
		const d = wall(t);
		return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes());
	};
	return Math.round((at(b) - at(a)) / 60_000);
}

// ── Where things go ──────────────────────────────────────────────────────────

/** Something dated, as a view places it: when it starts and ends in the user's zone (an all-day
    one from its first day's midnight to the day after its last). */
export interface Span {
	key: string;
	from: Date;
	to: Date;
	all_day: boolean;
	/** Laid before others on a day when lower: events, then tasks, then automations' runs. */
	rank?: number;
}

/** A span drawn among the hours: its day's index in the range, its top and bottom in minutes
    from midnight, and its column among those it overlaps, of `cols`. */
export interface Placed {
	key: string;
	day: number;
	top: number;
	bottom: number;
	col: number;
	cols: number;
}

/** The shortest a timed thing is drawn, in minutes, so a task or a run at a time can be seen. */
export const LEAST_MINUTES = 30;

/** Whether a span goes in the all-day row: all day, or a day long or more. */
export const allDayRow = (s: Span) => s.all_day || s.to.getTime() - s.from.getTime() >= DAY_MS;

/** Timed spans among the hours of `days`, each day's piece of one that passes midnight, and side
    by side where they overlap, as Google Calendar lays them out: in each cluster of overlapping
    ones, each takes the first column free when it starts, and every one is as narrow as the
    cluster's columns. */
export function placeTimed(spans: Span[], days: Date[]): Placed[] {
	const out: Placed[] = [];
	days.forEach((day, i) => {
		const lo = day.getTime(), hi = addDays(day, 1).getTime();
		const pieces = spans
			.filter((s) => !allDayRow(s) && s.from.getTime() < hi && (s.to.getTime() > lo || (s.to.getTime() === s.from.getTime() && s.from.getTime() >= lo)))
			.map((s) => {
				const top = Math.max(0, (s.from.getTime() - lo) / 60_000);
				const end = Math.min(1440, (s.to.getTime() - lo) / 60_000);
				return { key: s.key, day: i, top, bottom: Math.min(1440, Math.max(end, top + LEAST_MINUTES)), col: 0, cols: 1 };
			})
			.sort((a, b) => a.top - b.top || b.bottom - a.bottom);
		let cluster: Placed[] = [];
		let reach = -1;
		const close = () => {
			const cols = Math.max(1, ...cluster.map((p) => p.col + 1));
			for (const p of cluster) p.cols = cols;
			cluster = [];
		};
		for (const p of pieces) {
			if (p.top >= reach) close();
			const ends: number[] = [];
			for (const q of cluster) ends[q.col] = Math.max(ends[q.col] ?? 0, q.bottom);
			let col = 0;
			while (ends[col] !== undefined && ends[col] > p.top) col++;
			p.col = col;
			cluster.push(p);
			reach = Math.max(reach, p.bottom);
			out.push(p);
		}
		close();
	});
	return out;
}

/** A span in a row of days (the all-day row, a week of Month): its first and last day's index in
    `days` and its lane, from the top. */
export interface Laned {
	key: string;
	first: number;
	last: number;
	lane: number;
}

/** Spans laid in lanes across `days`, each in the highest lane free on all its days: longer first,
    as Google lays out its all-day events, then by `rank`. With `all` every span is laid, timed ones on their day
    (Month); otherwise only the all-day row's. */
export function lanes(spans: Span[], days: Date[], all = false): Laned[] {
	if (!days.length) return [];
	const index = (d: Date) => daysBetween(days[0], d);
	const at = days.map((d) => index(d));
	const out: Laned[] = [];
	const taken: boolean[][] = [];
	const fitted = spans
		.filter((s) => all || allDayRow(s))
		.flatMap((s) => {
			const a = index(new Date(s.from.getFullYear(), s.from.getMonth(), s.from.getDate()));
			// An end at midnight ends the day before.
			const endDay = new Date(s.to.getTime() - (s.to > s.from ? 1 : 0));
			const b = index(new Date(endDay.getFullYear(), endDay.getMonth(), endDay.getDate()));
			const first = at.findIndex((x) => x >= a);
			let last = -1;
			for (let i = at.length - 1; i >= 0; i--) if (at[i] <= b) { last = i; break; }
			return first >= 0 && last >= first ? [{ s, first, last }] : [];
		})
		.sort((x, y) => x.first - y.first || y.last - y.first - (x.last - x.first) || (x.s.rank ?? 0) - (y.s.rank ?? 0) || x.s.from.getTime() - y.s.from.getTime());
	for (const { s, first, last } of fitted) {
		let lane = 0;
		while (taken[lane]?.slice(first, last + 1).some(Boolean)) lane++;
		taken[lane] ??= [];
		for (let i = first; i <= last; i++) taken[lane][i] = true;
		out.push({ key: s.key, first, last, lane });
	}
	return out;
}

/** The day a wall-clock text names, or today. */
export const dayOf = (text: string | null | undefined): Date => parse_day(text) ?? new Date(new Date().setHours(0, 0, 0, 0));

/** When something is, in words: "Monday 9 November 2026, 9:00 a.m. – 10:00 a.m.", an all-day
    one its days (the card's and the Event editor's). */
export function whenText(i: { start: string; end: string; all_day: boolean; start_at?: string; end_at?: string }, locale: string): string {
	const date = new Intl.DateTimeFormat(locale, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
	const hm = new Intl.DateTimeFormat(locale, { timeStyle: 'short' });
	if (i.all_day) {
		const a = date.format(wall(i.start));
		return i.end && i.end !== i.start ? `${a} – ${date.format(wall(i.end))}` : a;
	}
	const from = wall(i.start_at ?? i.start), to = wall(i.end_at ?? i.end);
	const day = date.format(from);
	if (from.getTime() === to.getTime()) return `${day}, ${hm.format(from)}`;
	const other = to.toDateString() !== from.toDateString();
	return `${day}, ${hm.format(from)} – ${other ? `${date.format(to)}, ` : ''}${hm.format(to)}`;
}

/* A time of day as JIG writes it everywhere (the Automations, Tasks, Mail, Chat and Calendar
   editors, the tray and Info): the language's own short time, "9:00 a.m." in English (Canada), "09:00" in
   British English, never a padded hour with AM or PM. No runes, so it's tested on its own;
   `when.ts` gives it the language shown (docs/architecture/i18n/language.md#dates-and-numbers). */

const formats = new Map<string, Intl.DateTimeFormat>();

/** The time of day at `at`, with seconds when asked. */
export function timeOf(d: Date, at: string, seconds = false): string {
	const key = `${at}|${seconds}`;
	let f = formats.get(key);
	if (!f) {
		f = new Intl.DateTimeFormat(at, { timeStyle: seconds ? 'medium' : 'short' });
		formats.set(key, f);
	}
	return f.format(d);
}

/** Whether a task due at a time today is still current or already past: "is due at 9:00 AM"
    or "was due at 9:00 AM". The engine lists a task only once it's due, so one that has just come
    due is still "is due"; it's "was due" a minute or more after its time. A date without a time is due all day. */
export function dueIsPast(due: string, now = new Date()): boolean {
	return due.includes('T') && new Date(due).getTime() + 60_000 <= now.getTime();
}

const dateTimes = new Map<string, Intl.DateTimeFormat>();

/** A date and its time of day in one go, so the language's own joiner sits between them ("Mon, Oct 6, 9:00 a.m."
    in English (Canada), "lun. 6 oct., 09 h 00" in French): never the two formatted apart and joined by a space.
    `date` is the date's parts as `Intl` has them (`weekday`, `day`, `month`, `year`). */
export function dateTimeOf(d: Date, at: string, date: Intl.DateTimeFormatOptions): string {
	const key = `${at}|${JSON.stringify(date)}`;
	let f = dateTimes.get(key);
	if (!f) {
		f = new Intl.DateTimeFormat(at, { ...date, hour: 'numeric', minute: '2-digit' });
		dateTimes.set(key, f);
	}
	return f.format(d);
}

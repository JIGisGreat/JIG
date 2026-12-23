/* A contact's dates as the Contact editor shows them (docs/editors/contact.md#layout): the next
   time a birthday or anniversary comes round, and the age or years it marks. A date kept
   without its year (`--MM-DD`) has no age; 29 February is the 28th in other years, as the
   engine's Birthdays calendar has it (`operations/contacts.py`). */

export interface NextDate {
	/** The day it next comes, today included. */
	on: Date;
	/** How many days until then: 0 today. */
	days: number;
	/** The age turned, or years marked, then; null without a year. */
	years: number | null;
}

/** When `value` (`YYYY-MM-DD` or `--MM-DD`) next comes round from `today`; null when it isn't a date. */
export function nextDate(value: string, today: Date): NextDate | null {
	const m = /^(\d{4}|--)-?(\d{2})-(\d{2})$/.exec(value.trim());
	if (!m) return null;
	const month = Number(m[2]) - 1;
	const day = Number(m[3]);
	if (month < 0 || month > 11 || day < 1 || day > 31) return null;
	const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
	const at = (year: number) => new Date(year, month, Math.min(day, new Date(year, month + 1, 0).getDate()));
	let on = at(start.getFullYear());
	if (on < start) on = at(start.getFullYear() + 1);
	const days = Math.round((on.getTime() - start.getTime()) / 86_400_000);
	const years = m[1] === '--' ? null : on.getFullYear() - Number(m[1]);
	return { on, days, years: years !== null && years >= 0 ? years : null };
}

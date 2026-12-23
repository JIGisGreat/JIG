/* The tray's clock (docs/editors/window/tray.md): what it shows, as Preferences › Interface ›
   Tray sets it, formatted in the language JIG is shown in by the browser's `Intl`, so the order of
   its parts and its words are the language's own. No runes, so it's tested on its own. */

export type ClockDate = 'off' | 'numbers' | 'month';
export type ClockHours = 'system' | '12' | '24';

export interface ClockPrefs {
	/** The date with the time: none, in numbers ("2026-11-09", as the language writes it) or
	    with the month's name ("Nov 9"). */
	date: ClockDate;
	weekday: boolean;
	/** The language's own, or 12- or 24-hour. */
	hours: ClockHours;
	seconds: boolean;
}

export const DEFAULT_CLOCK: ClockPrefs = { date: 'month', weekday: true, hours: 'system', seconds: false };

const DATES: ClockDate[] = ['off', 'numbers', 'month'];
const HOURS: ClockHours[] = ['system', '12', '24'];

/** Saved settings, the default for what's missing or unknown. */
export function asClock(saved: unknown): ClockPrefs {
	const s = (saved && typeof saved === 'object' ? saved : {}) as Partial<Record<keyof ClockPrefs, unknown>>;
	return {
		date: DATES.includes(s.date as ClockDate) ? (s.date as ClockDate) : DEFAULT_CLOCK.date,
		weekday: typeof s.weekday === 'boolean' ? s.weekday : DEFAULT_CLOCK.weekday,
		hours: HOURS.includes(s.hours as ClockHours) ? (s.hours as ClockHours) : DEFAULT_CLOCK.hours,
		seconds: s.seconds === true
	};
}

/** The parts the clock shows. */
export function clockFormat(p: ClockPrefs): Intl.DateTimeFormatOptions {
	return {
		...(p.weekday ? { weekday: 'short' } : {}),
		...(p.date === 'numbers' ? { year: 'numeric', month: '2-digit', day: '2-digit' } : p.date === 'month' ? { month: 'short', day: 'numeric' } : {}),
		hour: p.hours === '24' ? '2-digit' : 'numeric',
		minute: '2-digit',
		...(p.seconds ? { second: '2-digit' } : {}),
		...(p.hours === 'system' ? {} : { hourCycle: p.hours === '12' ? 'h12' : 'h23' })
	};
}

export const clockText = (at: Date, p: ClockPrefs, locale: string): string => at.toLocaleString(locale, clockFormat(p));

/** The day written out, as the tray's pop-up heads it: "Monday, November 9, 2026". */
export const dayText = (at: Date, locale: string): string =>
	at.toLocaleDateString(locale, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });

/** How long until the clock's text next changes, in milliseconds: the next second or minute. */
export function untilTick(at: Date, p: ClockPrefs): number {
	const ms = at.getMilliseconds();
	return p.seconds ? 1000 - ms : (60 - at.getSeconds()) * 1000 - ms;
}

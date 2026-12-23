/* Times as editors show them (the Automations and Tasks editors). The engine sends seconds since 1970.
   Their words are wrapped and their units are `Intl`'s, in the language's locale
   (docs/architecture/i18n/language.md#dates-and-numbers). */

import { locale, t } from '#lib/i18n/i18n.svelte.ts';
import { dateTimeOf, timeOf } from './time-of-day.ts';

const DAY = 86400000;

function dayStart(d: Date): number {
	return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

/** The time of day in the language shown, "9:00 a.m." in English (Canada): every time JIG
    writes goes through it (`time-of-day.ts`). */
export const timeOfDay = (d: Date, seconds = false) => timeOf(d, locale(), seconds);

const clock = (d: Date) => timeOfDay(d);

/** "Today 8:00 a.m.", "Tomorrow 8:00 a.m.", "Mon, Oct 6 8:00 a.m.". */
export function when(seconds: number | null | undefined): string {
	if (seconds == null) return '—';
	const d = new Date(seconds * 1000);
	const days = Math.round((dayStart(d) - dayStart(new Date())) / DAY);
	if (days === 0) return t('Today {time}', { time: clock(d) });
	if (days === 1) return t('Tomorrow {time}', { time: clock(d) });
	if (days === -1) return t('Yesterday {time}', { time: clock(d) });
	const sameYear = d.getFullYear() === new Date().getFullYear();
	return dateTimeOf(d, locale(), { weekday: 'short', day: 'numeric', month: 'short', ...(sameYear ? {} : { year: 'numeric' }) });
}

// Made once per language: a list's tooltips call `exact` for every row (F48d's known hosts).
let exactIn: { locale: string; format: Intl.DateTimeFormat } | null = null;

/** The full date and time, for a tooltip. */
export function exact(seconds: number | null | undefined): string {
	if (seconds == null) return '';
	const at = locale();
	if (exactIn?.locale !== at) exactIn = { locale: at, format: new Intl.DateTimeFormat(at, { dateStyle: 'full', timeStyle: 'short' }) };
	return exactIn.format.format(new Date(seconds * 1000));
}

/** "in 5 min", "in 3 h", "2 days ago". */
export function relative(seconds: number | null | undefined): string {
	if (seconds == null) return '';
	const diff = seconds * 1000 - Date.now();
	const abs = Math.abs(diff);
	const later = diff >= 0;
	if (abs < 60000) return later ? t('in less than a minute') : t('less than a minute ago');
	if (abs < 3600000) {
		const n = Math.round(abs / 60000);
		return later ? t('in {n} min', { n }) : t('{n} min ago', { n });
	}
	if (abs < DAY) {
		const n = Math.round(abs / 3600000);
		return later ? t('in {n} h', { n }) : t('{n} h ago', { n });
	}
	const n = Math.round(abs / DAY);
	return later ? t(['in {n} day', 'in {n} days'], { n }) : t(['{n} day ago', '{n} days ago'], { n });
}

/** How a unit is written beside its number: English's narrow "0.42s", and the short form where the
    language spaces it ("0,0 s" in French, whose narrow form has no space). */
const unitDisplay = () => (locale().split('-')[0] === 'en' ? 'narrow' : 'short');

/** A number of seconds with the language's unit, "0.42s" in English (Canada). */
export const seconds = (n: number, digits = 0) =>
	new Intl.NumberFormat(locale(), {
		style: 'unit', unit: 'second', unitDisplay: unitDisplay(), minimumFractionDigits: digits, maximumFractionDigits: digits
	}).format(n);

/** A local date and time for a `datetime-local` field, "2026-10-06T08:00". */
export function localInput(d = new Date()): string {
	const pad = (n: number) => String(n).padStart(2, '0');
	return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** Duration in ms, "0.42s" or "2m 5s" in English (Canada), in the language's units. */
export function duration(ms: number | null | undefined): string {
	if (ms == null) return '';
	const s = ms / 1000;
	if (s < 60) return seconds(s, 2);
	const minutes = Math.floor(s / 60), rest = Math.round(s % 60);
	if (unitDisplay() === 'narrow') return new Intl.DurationFormat(locale(), { style: 'narrow' }).format({ minutes, seconds: rest });
	// "2 min 5 s": the short forms side by side, not joined with a word.
	return `${new Intl.NumberFormat(locale(), { style: 'unit', unit: 'minute', unitDisplay: 'short' }).format(minutes)} ${seconds(rest)}`;
}


/** A number of milliseconds with the language's unit, "5ms" in English (Canada). */
export const milliseconds = (n: number) =>
	new Intl.NumberFormat(locale(), { style: 'unit', unit: 'millisecond', unitDisplay: unitDisplay(), maximumFractionDigits: 0 }).format(n);

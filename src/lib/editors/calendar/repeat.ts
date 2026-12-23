/* An event's Repeat as Google Calendar offers it (docs/editors/calendar.md#sidebar): the choices
   from its start, and a rule in words, which the Calendar editor's sidebar picks from and the
   Event editor says. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { wall } from './dates.ts';

export const NONE = 'none';
export const CUSTOM = '__custom';
const CODES = ['SU', 'MO', 'TU', 'WE', 'TH', 'FR', 'SA'];

/** Google's choices for an event starting at `start`, Doesn't Repeat first and Custom… last. */
export function repeatChoices(start: string, locale: string): { value: string; label: string }[] {
	const d = wall(start);
	const name = d.toLocaleDateString(locale, { weekday: 'long' });
	const nth = Math.ceil(d.getDate() / 7);
	const last = d.getDate() + 7 > new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
	const which = [t('first'), t('second'), t('third'), t('fourth'), t('fifth')][nth - 1];
	return [
		{ value: NONE, label: t('Doesn’t Repeat') },
		{ value: 'FREQ=DAILY', label: t('Daily') },
		{ value: `FREQ=WEEKLY;BYDAY=${CODES[d.getDay()]}`, label: t('Weekly on {day}', { day: name }) },
		{ value: `FREQ=MONTHLY;BYDAY=${nth}${CODES[d.getDay()]}`, label: t('Monthly on the {nth} {day}', { nth: which, day: name }) },
		...(last ? [{ value: `FREQ=MONTHLY;BYDAY=-1${CODES[d.getDay()]}`, label: t('Monthly on the last {day}', { day: name }) }] : []),
		{ value: `FREQ=MONTHLY;BYMONTHDAY=${d.getDate()}`, label: t('Monthly on day {n}', { n: d.getDate() }) },
		{ value: 'FREQ=YEARLY', label: t('Yearly on {date}', { date: d.toLocaleDateString(locale, { day: 'numeric', month: 'long' }) }) },
		{ value: 'FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR', label: t('Every Weekday (Monday to Friday)') },
		{ value: CUSTOM, label: t('Custom…') }
	];
}

/** A rule in words, as its choice says it ("Weekly on Tuesday"), or the rule itself when it's
    none of them; empty when it doesn't repeat. The rule given is from the series' first start. */
export function repeatText(rule: string | null, start: string, locale: string): string {
	if (!rule) return '';
	return repeatChoices(start, locale).find((c) => c.value === rule)?.label ?? t('Repeats: {rule}', { rule });
}

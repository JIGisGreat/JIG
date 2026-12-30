/* Calendar reminders as the window shows them (docs/communication/calendar/reminders.md#reminders): the
   engine fires each one, whether or not a window is open, and every open window shows it as a
   toast with Open under the tray, which lists it too (`app/tray/`), and as a desktop notification
   when Preferences turns them on. Open shows the
   event in an Event editor (`showEventPage`); an Event editor's Show in Calendar shows it in a
   Calendar editor (`showInCalendar`). Imported once by the window. */

import { onReminder, type Reminder } from '#lib/app/engine.svelte.ts';
import { systemNotify } from '#lib/app/notifications.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { when } from '#lib/app/when.ts';
import { locale, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { addDays, dayOf, sameDay } from './dates.ts';
import { calendarSpace } from './calendar-view.svelte.ts';
import { showEventPage } from './event-space.ts';

// How long a reminder's toast stays, in milliseconds: longer than a run's.
const SHOWN = 30_000;

/** What a reminder says: "“Standup”: Today 09:00", or an all-day one's day. */
export function reminderText(r: Reminder): string {
	const title = r.title || t('Untitled');
	if (!r.all_day && r.start_at) {
		const at = when(new Date(r.start_at).getTime() / 1000);
		return r.missed ? rpt('Missed while JIG was off: “{title}”, {when}', { title, when: at }) : rpt('“{title}”: {when}', { title, when: at });
	}
	const day = dayOf(r.start);
	const today = new Date(new Date().setHours(0, 0, 0, 0));
	if (sameDay(day, today)) return rpt('“{title}” is today', { title });
	if (sameDay(day, addDays(today, 1))) return rpt('“{title}” is tomorrow', { title });
	return rpt('“{title}” is on {date}', { title, date: day.toLocaleDateString(locale(), { weekday: 'long', day: 'numeric', month: 'long' }) });
}

/** Show an event in a Calendar editor: its day, selected, with the sidebar open and its calendar
    shown. */
export async function showInCalendar(r: Pick<Reminder, 'event' | 'start' | 'calendar'>): Promise<void> {
	const area = await editorArea('calendar');
	if (!area) return;
	const s = calendarSpace(area);
	s.date = r.start.slice(0, 10);
	s.query = '';
	s.hidden = s.hidden.filter((h) => h !== r.calendar);
	s.selected = `e:${r.event}`;
	s.picked = [];
	s.sidebar = true;
}

onReminder((r) => {
	const text = reminderText(r);
	const open = () => void showEventPage(r.event);
	toast.info(text, SHOWN, { label: t('Open'), onclick: open }, true);
	systemNotify(text, r.location, open);
});

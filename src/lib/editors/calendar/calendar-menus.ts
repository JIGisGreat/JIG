/* The Calendar editor's menus and keys (docs/editors/calendar.md#keys): Event (and an item's
   right-click), View, a calendar's right-click, and Google Calendar's keys where every editor's
   don't come first, for one CalendarView. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { setView } from '#lib/app/interface.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { createCalendar, createEvent, deleteCalendar, syncCalendar, type AgendaItem, type CalendarDisplay, type CalendarInfo } from './calendar.svelte.ts';
import { keyOf, movable, openLabel, type CalendarView } from './calendar-view.svelte.ts';
import { overlayOpen } from '#lib/utils/overlay_open.ts';

export const DISPLAYS: { value: CalendarDisplay; label: () => string; key: () => string | undefined; icon: string }[] = [
	{ value: 'day', label: () => t('Day'), key: () => t('1', null, 'key'), icon: 'lucide:calendar-1' },
	{ value: 'week', label: () => t('Week'), key: () => t('2', null, 'key'), icon: 'lucide:calendar-range' },
	{ value: 'month', label: () => t('Month'), key: () => t('3', null, 'key'), icon: 'lucide:calendar-days' },
	{ value: 'schedule', label: () => t('Schedule'), key: () => t('4', null, 'key'), icon: 'lucide:list' },
	{ value: 'days', label: () => t('Days'), key: () => undefined, icon: 'lucide:columns-3' }
];

/** What acts on the item `i` (or every selected one, while several are). */
function itemItems(cv: CalendarView, i: AgendaItem | undefined): MenuButtonItem[] {
	const several = cv.pk.many;
	const items = several ? cv.chosen : i ? [i] : [];
	const can = items.some(movable);
	const one = !several ? i : undefined;
	return [
		...(onWall() ? [] : [{ id: 'open', label: openLabel(one), icon: 'lucide:square-arrow-out-up-right', disabled: !one, onclick: () => one && cv.open(one) }]),
		{
			id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', disabled: one?.kind !== 'event' || !movable(one),
			onclick: () => {
				if (one?.kind !== 'event') return;
				const { title, description, location, start, end, all_day, zone, repeat, reminders, busy, status, url, calendar, links } = one;
				void createEvent({ title, description, location, start, end, all_day, zone, repeat, reminders, busy, status, url, calendar, links }, t('Duplicate Event')).then(() => cv.load());
			}
		},
		{
			id: 'delete', label: several ? t(['Delete {n} Item', 'Delete {n} Items'], { n: items.length }) : t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'),
			separator: true, disabled: !can, onclick: () => void cv.remove(items)
		}
	];
}

export const eventMenu = (cv: CalendarView): MenuButtonItem[] => [
	{ id: 'new', label: t('New Event'), icon: 'lucide:plus', keys: t('C', null, 'key'), onclick: () => newAtCentre(cv) },
	...itemItems(cv, cv.selected).map((x, n) => (n === 0 ? { ...x, separator: true } : x))
];

/** C, or New: the card for a new event, in the middle of the area. */
export function newAtCentre(cv: CalendarView): void {
	const box = document.querySelector(`[data-area="${cv.area.id}"]`)?.getBoundingClientRect();
	cv.quickNew(box ? box.left + box.width / 2 - 160 : 200, box ? box.top + box.height / 3 : 200);
}

export function viewMenu(cv: CalendarView): MenuButtonItem[] {
	const { space, area, display } = cv;
	return [
		...DISPLAYS.map((d) => ({
			id: d.value, label: d.label(), icon: d.icon, keys: d.key(), checked: display === d.value,
			onclick: () => cv.setDisplay(d.value)
		}) as MenuButtonItem),
		{
			id: 'weekends', label: t('Show Weekends'), separator: true, checked: cv.weekends,
			onclick: () => setView(area, 'weekends', !cv.weekends)
		},
		{ id: 'calendars', label: t('Calendars'), keys: t('T', null, 'key'), separator: true, checked: space.calendars, onclick: () => (space.calendars = !space.calendars) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
		{
			id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', separator: true,
			description: tip('Sync the accounts’ and subscribed calendars shown now, and look again at what’s on'),
			onclick: () => {
				for (const c of cv.scoped) if (c.kind !== 'local' && !space.hidden.includes(c.id)) void syncCalendar(c.id);
				void cv.load();
			}
		},
		{ id: 'new-calendar', label: t('New Calendar'), icon: 'lucide:calendar-plus', description: tip('A calendar of your own, kept in JIG'), onclick: () => void newCalendar(cv) },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
	];
}

export async function newCalendar(cv: CalendarView): Promise<void> {
	cv.space.calendars = true;
	const made = await createCalendar();
	if (made) cv.renaming = made.id;
}

/** A calendar's right-click (docs/editors/calendar.md#layout). */
export function calendarContext(cv: CalendarView, c: CalendarInfo, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	openContextMenu(e.clientX, e.clientY, [
		{ id: 'new', label: t('New Calendar'), icon: 'lucide:calendar-plus', onclick: () => void newCalendar(cv) },
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', separator: true, onclick: () => (cv.renaming = c.id) },
		{ id: 'icon', label: t('Icon…'), icon: 'lucide:smile-plus', onclick: () => (cv.icon_for = c.id) },
		{ id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', disabled: c.kind === 'local', description: c.kind === 'local' ? tip('A calendar of your own has nothing to fetch') : undefined, onclick: () => void syncCalendar(c.id) },
		...collectionItems([c.key], []),
		c.kind === 'account'
			? { id: 'delete', label: t('Remove from JIG'), icon: 'lucide:trash-2', separator: true, description: tip('Kept on its server, and not added again until Preferences › Connections › Accounts shows it'), onclick: () => void deleteCalendar(c.id) }
			: { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, description: tip('With its events'), onclick: () => void deleteCalendar(c.id) }
	], c.name);
}

/** An item's right-click: its own, or every selected one's while several are. */
export function itemContext(cv: CalendarView, i: AgendaItem, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	cv.pk.under(keyOf(i));
	const title = cv.pk.many ? t(['{n} item', '{n} items'], { n: cv.chosen.length }) : i.title || t('(No title)');
	openContextMenu(e.clientX, e.clientY, itemItems(cv, cv.pk.many ? undefined : i), title);
}

const BY_KEY: Record<string, CalendarDisplay> = { '1': 'day', d: 'day', '2': 'week', w: 'week', '3': 'month', m: 'month', '4': 'schedule' };

export function keydown(cv: CalendarView, e: KeyboardEvent, search: () => void): void {
	if (layout.hovered !== cv.area.id || typing(e) || e.ctrlKey || e.metaKey) return;
	const { space } = cv;
	const key = e.key.toLowerCase();
	if (e.altKey) {
		if (key !== 'a') return;
		cv.pk.selectAll(false);
	} else if (e.shiftKey) return;
	else if (BY_KEY[key]) cv.setDisplay(BY_KEY[key]);
	else if (key === 'a') cv.pk.selectAll(true);
	else if (key === 'n') space.sidebar = !space.sidebar;
	else if (key === 't') space.calendars = !space.calendars;
	else if (key === 'home') cv.today();
	else if (key === 'j' || key === 'pagedown') cv.step(1);
	else if (key === 'k' || key === 'pageup') cv.step(-1);
	else if (key === 'c') newAtCentre(cv);
	else if (key === '/') search();
	else if (key === 'x' || key === 'delete') void cv.remove();
	else if (key === 'escape' && cv.card && !overlayOpen()) cv.card = null;
	else return;
	e.preventDefault();
}

/* The kinds of trigger an automation can be given (docs/automation/triggers.md#kinds), as the
   sidebar's Add Trigger and a phone's New Automation offer them, and each one's starting
   settings. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { zoned_input } from '#lib/utils/calendar.ts';
import type { Repeat, Trigger } from './automations.svelte.ts';

export interface TriggerChoice {
	id: string;
	kind: Trigger['kind'];
	repeat?: Repeat;
	icon: string;
	readonly label: string;
}

/** In the order they're offered; Start-up begins the ones that aren't schedules. */
export const TRIGGER_CHOICES: TriggerChoice[] = [
	{ id: 'days', kind: 'schedule', repeat: 'days', icon: 'lucide:calendar-days', get label() { return t('On Days and Times'); } },
	{ id: 'interval', kind: 'schedule', repeat: 'interval', icon: 'lucide:repeat', get label() { return t('Every Interval'); } },
	{ id: 'once', kind: 'schedule', repeat: 'once', icon: 'lucide:calendar-clock', get label() { return t('Once'); } },
	{ id: 'cron', kind: 'schedule', repeat: 'cron', icon: 'lucide:clock', get label() { return t('Cron Expression'); } },
	{ id: 'startup', kind: 'startup', icon: 'lucide:power', get label() { return t('At Start-up'); } },
	{ id: 'calendar_event', kind: 'calendar_event', icon: 'lucide:calendar', get label() { return t('Calendar Event'); } },
	{ id: 'mail_received', kind: 'mail_received', icon: 'lucide:mail', get label() { return t('Mail Received'); } },
	{ id: 'file_changed', kind: 'file_changed', icon: 'lucide:folder-sync', get label() { return t('File Changed'); } },
	{ id: 'form_submitted', kind: 'form_submitted', icon: 'lucide:send', get label() { return t('Form Submitted'); } }
];

/** A trigger of a kind with its starting settings, without the id the engine gives it. Once's time
    (an hour from now) and Every's start (now) are in `zone`, the time zone it's read in: the
    system's, the engine's, as a trigger naming none is (this browser's when empty). */
export function newTrigger(kind: Trigger['kind'], repeat?: Repeat, zone = ''): Omit<Trigger, 'id'> {
	const tr = { kind } as Trigger;
	if (kind === 'schedule') {
		tr.repeat = repeat ?? 'days';
		if (tr.repeat === 'days') Object.assign(tr, { days: [0, 1, 2, 3, 4], times: ['08:00'] });
		if (tr.repeat === 'interval') Object.assign(tr, { every: 1, unit: 'hours', start: zoned_input(new Date(), zone) });
		if (tr.repeat === 'once') tr.at = zoned_input(new Date(Date.now() + 3600000), zone);
		if (tr.repeat === 'cron') tr.cron = '0 8 * * 1-5';
	}
	if (kind === 'calendar_event') Object.assign(tr, { calendars: [], match: '', at: 'start', offset: -15 });
	if (kind === 'mail_received') Object.assign(tr, { accounts: [], folder: 'inbox', from: [], subject: '', subject_is: false });
	if (kind === 'file_changed') Object.assign(tr, { folder: '', pattern: '', depth: 0, changes: ['created'] });
	if (kind === 'form_submitted') Object.assign(tr, { sites: [], match: '' });
	return tr;
}

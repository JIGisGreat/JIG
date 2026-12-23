/* The time of day an Info row shows, in the language shown: the log's entries and a container's
   lines alike. */

import { locale } from '#lib/i18n/i18n.svelte.ts';
import { timeOf } from '#lib/app/time-of-day.ts';

export const clockTime = (seconds: number) =>
	timeOf(new Date(seconds * 1000), locale(), true);

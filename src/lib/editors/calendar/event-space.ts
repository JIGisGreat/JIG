/* The Event editor's area state and which event it shows (docs/editors/event.md), as the Task
   editor's (`tasks/task-space.ts`). */

import { layout, space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { areasOf, takeArea } from '#lib/app/open-editor.svelte.ts';

/** An Event editor's area state. */
export interface EventSpace extends Record<string, unknown> {
	/** Keep `event` here rather than follow the active event (Blender's pin). */
	pinned:  boolean;
	event:   string | null;
	sidebar: boolean;
	/** Its sections that are closed: `description`, `attendees`, `occurrences`, `work`, `history`. */
	closed:  string[];
}

export const eventSpace = (area: AreaLeaf) => space<EventSpace>(area, 'event', () => ({ pinned: false, event: null, sidebar: true, closed: [] }));

/** Opens or closes one of an Event editor's sections. */
export function setEventSection(sp: EventSpace, name: string, open: boolean): void {
	sp.closed = open ? sp.closed.filter((x) => x !== name) : [...sp.closed, name];
}

/** The id of the event an Event editor shows: its own when pinned, else the active one. */
export function eventShown(area: AreaLeaf): string | null {
	const sp = eventSpace(area);
	return sp.pinned ? sp.event : layout.activeEvent;
}

/** Show an event in an Event editor (double-clicking it, More Options, a reminder's Open): it
    becomes the active event, which this workspace's Event editors show unless they keep another;
    with none to show it, a pop-up opens, since the user was browsing their days
    (docs/editors/event.md#opening-it). */
export async function showEventPage(id: string): Promise<void> {
	layout.activeEvent = id;
	if (areasOf('event').some((a) => eventShown(a) === id)) return;
	await takeArea('event', 'popup');
}

/* What's New (docs/editors/window/commands.md#whats-new): whether it's open and the newest entry
   the user has seen, kept with the layout (`whats_new`). It opens by itself once the layout loads
   when an entry is newer than that. */

import { notes } from './notes.ts';
import { BEFORE_NOTES, compareTags, seenAfter, seenAtStart, unseen } from './order.ts';

export const whatsNew = $state<{ open: boolean; seen: string | null; shown: string | null }>({ open: false, seen: null, shown: null });

/** The newest entry's tag. */
export const newest = (): string => notes().map((n) => n.id).sort(compareTags).at(-1) ?? BEFORE_NOTES;

/** Take what the saved layout says, and open the window when there's something new. A new
    install (`first`: a layout the editor never saved) has seen everything; a layout from before
    What's New (none saved in it) has seen v0.1. */
export function setWhatsNew(saved: unknown, first: boolean): void {
	whatsNew.seen = seenAtStart(saved, first, newest());
	if (unseen(newest(), whatsNew.seen)) openWhatsNew();
}

/** Open it, marking what's new since what was seen while it's open. */
export function openWhatsNew(): void {
	whatsNew.shown = whatsNew.seen;
	whatsNew.open = true;
}

/** Close it, everything in it now seen. An install moved back a build keeps the newer one it
    saw, so going forward again doesn't show that build's entry twice. */
export function closeWhatsNew(): void {
	whatsNew.open = false;
	whatsNew.seen = seenAfter(newest(), whatsNew.seen);
}

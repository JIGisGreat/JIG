/* A short note in the status bar's middle, for what the window says without a toast or an Info line
   (docs/editors/window/status-bar.md#what-it-shows): a link let go that was refused, what a copy
   did, a run that couldn't start. It goes by itself after a few seconds, and a newer one replaces
   it. */

export const statusNote = $state<{ text: string | null; error: boolean }>({ text: null, error: false });

let timer: ReturnType<typeof setTimeout> | undefined;

/** Say `text` in the status bar for `ms` milliseconds; `error` draws it as a failure. */
export function sayInStatus(text: string, error = false, ms = 4000): void {
	statusNote.text = text;
	statusNote.error = error;
	clearTimeout(timer);
	timer = setTimeout(() => (statusNote.text = null), ms);
}

/** Take `text` down if it's still what's said: what was said while something ran, once it's done. */
export function unsayInStatus(text: string): void {
	if (statusNote.text === text) statusNote.text = null;
}

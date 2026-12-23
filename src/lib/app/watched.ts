/* What this window shows of the disk, for the engine to watch for changes made outside JIG
   (docs/architecture/file-watching.md#whats-watched): each File Browser's and file dialog's
   folder and the folders open in its tree, and each Text Editor's file. An editor gives what it
   shows from an `$effect`, `$effect(() => watchShown(paths))`, and it's dropped when the effect
   runs again or the area goes. The window's whole set is sent as one message once the effects
   that changed it have run, and only when it's different. */

import { sayToEngine } from './engine.svelte.ts';

// The most paths the engine takes from a window.
const MAX_PATHS = 256;

const shown = new Map<symbol, readonly string[]>();
let due = false;
let said = '';

/** Watch `paths` until the function returned is called. */
export function watchShown(paths: readonly string[]): () => void {
	const key = Symbol();
	shown.set(key, paths);
	soon();
	return () => {
		shown.delete(key);
		soon();
	};
}

function soon(): void {
	if (due) return;
	due = true;
	queueMicrotask(() => {
		due = false;
		const paths = [...new Set([...shown.values()].flat())].sort().slice(0, MAX_PATHS);
		const text = JSON.stringify(paths);
		if (text === said) return;
		said = text;
		sayToEngine('watch', { paths });
	});
}

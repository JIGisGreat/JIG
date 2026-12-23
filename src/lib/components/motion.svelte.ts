/* Whether the window moves less (docs/editors/preferences/interface.md): the system's Reduce
   Motion, or Preferences' own, either one. It's put on the page as `data-motion="reduce"`, which
   CSS follows (`:root[data-motion='reduce'] …`) rather than `prefers-reduced-motion`, so the
   preference reaches everything the system's does; code asks `reduced()`. */

import { MediaQuery } from 'svelte/reactivity';

const system = new MediaQuery('(prefers-reduced-motion: reduce)');

/** Preferences › Interface › Reduce Motion, set by the window from the layout. */
export const motion = $state({ preferred: false });

/** Less motion, as the system or Preferences asks. Reactive. */
export const reduced = (): boolean => motion.preferred || system.current;

/** Put it on the page. Call from an effect (the root layout's). */
export function applyMotion(): void {
	const root = document.documentElement;
	if (reduced()) root.dataset.motion = 'reduce';
	else delete root.dataset.motion;
}

/* Whether the window is a phone's (docs/editors/window/phone.md), chosen by the page's width
   alone, for the window (`app/phone/`) and for the design system's own components, which draw
   for a phone too (a menu's submenus in place, no shortcut hints). */

import { MediaQuery } from 'svelte/reactivity';

/** At this width or narrower, the window is a phone's: the design system's `--breakpoint-sm`
    (src/lib/styles/tokens/breakpoints.css, 480px), read once from the page so the tokens stay
    the one place it's set. Every phone held upright is narrower (the largest about 440px), while
    a desktop window narrowed to half a screen keeps its areas. The fallback is for a page
    without the tokens (none, in practice). */
export const PHONE_WIDTH =
	(typeof document !== 'undefined' && getComputedStyle(document.documentElement).getPropertyValue('--breakpoint-sm').trim()) || '480px';

const narrow = new MediaQuery(`(max-width: ${PHONE_WIDTH})`);

/** Whether the window is drawn for a phone. */
export const narrowWindow = (): boolean => narrow.current;

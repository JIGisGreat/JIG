/* The sidebar's body, which scrolls its tab (`EditorSidebar.svelte`), for a tab that scrolls
   itself to a place: the Docs tab. The body's padding is `--esb-pad`, for what's sticky in it. */

import { getContext, setContext } from 'svelte';

const BODY = Symbol('sidebar body');

/** Give the sidebar's body to its tabs; the sidebar calls it as it sets up. */
export function giveSidebarBody(body: () => HTMLElement | null): void {
	setContext(BODY, body);
}

/** The sidebar's body, null outside a sidebar; called as the tab sets up. */
export function sidebarBody(): () => HTMLElement | null {
	return getContext<(() => HTMLElement | null) | undefined>(BODY) ?? (() => null);
}

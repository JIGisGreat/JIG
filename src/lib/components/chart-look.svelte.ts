/* When the page's look changes (docs/graph/charts.md#colours): the side chosen or the system's,
   or the theme, all put on <html> (`app/appearance.svelte.ts`, `app/app-theme.svelte.ts`).
   Charts draw with colours read from the tokens, which CSS can't change on a canvas, so they read them again when `lookKey()`
   moves. Every chart follows the one observer of <html>, `rootChanged`. A part of the page with a
   look of its own, as a layout's page has (`editors/layout/page-look.ts`), gives the charts in it
   its own key too (`setLocalLook`), so they follow its theme and side as well (H70). */

import { getContext, setContext } from 'svelte';
import { MediaQuery } from 'svelte/reactivity';
import { rootChanged } from '#lib/utils/root_changes.svelte.ts';

const dark = new MediaQuery('(prefers-color-scheme: dark)');

/** A key that changes when the look does: read it in an effect to follow it. */
export function lookKey(): string {
	rootChanged();
	const root = document.documentElement;
	return `${root.getAttribute('data-theme')}:${root.getAttribute('data-look')}:${dark.current}:${root.getAttribute('style')}`;
}

const LOCAL = Symbol('local look');

/** For the components under this one: a key that changes when their part of the page's own look
    does, its theme's style on an element of its own. Called while a component is set up. */
export function setLocalLook(key: () => string): void {
	setContext(LOCAL, key);
}

/** The key of the part of the page this component is in, if it has a look of its own. Called
    while a component is set up. */
export function localLook(): (() => string) | undefined {
	return getContext<(() => string) | undefined>(LOCAL);
}

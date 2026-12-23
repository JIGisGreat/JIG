/* Changes to the look put on <html>: the side chosen, `data-theme` (`app/appearance.svelte.ts`),
   the theme's `data-look` (`app/app-theme.svelte.ts`), and its inline style, where Resolution
   Scale's font size is set. One observer
   for everything that follows them, kept while anything reads it. */

import { createSubscriber } from 'svelte/reactivity';

/** Read in an effect or a derived to follow a change to the root's theme or style. */
export const rootChanged = createSubscriber((update) => {
	const seen = new MutationObserver(update);
	seen.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'data-look', 'style'] });
	return () => seen.disconnect();
});

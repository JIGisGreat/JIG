/* The row selected in a Sites editor's list kept in view
   (docs/editors/sites/list-and-sidebar.md#the-list): brought into view once each time the selection
   changes (J and K, a click, a row made by New Page or New Post once the list has it), never again
   as the list changes under it. Called as SiteRows and TemplateRows set up. */

import { untrack } from 'svelte';
import type { SitesView } from './sites-view.svelte.ts';

export function revealing(view: () => SitesView, list: () => { reveal(index: number): void } | undefined): void {
	/** The row last brought into view. */
	let shown: string | null = null;
	$effect(() => {
		const sv = view();
		const key = sv.space.selected;
		const order = sv.order;
		const l = list();
		if (!key) {
			shown = null;
			return;
		}
		if (key === shown || !l) return;
		const at = order.indexOf(key);
		if (at < 0) return;
		shown = key;
		untrack(() => l.reveal(at));
	});
}

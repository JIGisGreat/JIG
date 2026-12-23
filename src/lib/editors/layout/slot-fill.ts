/* What fills a Web Template's slots where it's drawn (docs/library/sites/building-a-site.md#slots):
   given as context by what draws a Page in its templates (the Layout Editor's canvas, the publish
   page) or a post in its own, and read by each Slot (./SlotWidget.svelte). The templates around a
   page are levels, outermost first (docs/library/sites/building-a-site.md#templates-in-templates):
   each level's Slots are filled by the next level's own components, and the last template's by the
   page's, or a post's Body. One context for every level, so nothing is nested per level. */

import type { Snippet } from 'svelte';
import type { WidgetInstance } from './instance.svelte.ts';

export const SLOT_FILL = Symbol('slot-fill');

export interface SlotFill {
	/** Whether `inst`'s Slots are filled here: it's a template drawn around what fills them, never
	    a page, nor a widget inside one. */
	fills: (inst: WidgetInstance) => boolean;
	/** Draws what fills the slot of `inst`, given its key (./slots.ts' `slotKey`). */
	fill: Snippet<[WidgetInstance, string]>;
	/** The fill's own style: the next level's Padding, which it has in its template's slots. */
	pad?: (inst: WidgetInstance) => string;
}

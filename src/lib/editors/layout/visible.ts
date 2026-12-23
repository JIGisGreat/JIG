/* A component's Visible (docs/editors/layout-editor/layout.md#visible): whether it's drawn, and
   how. Off, it's left out and takes no room; Edit mode draws it, marked, to be picked. A published
   page draws one bound to a Switch or a Choice anyway, hidden while it's off, and marks both for
   the site's script, which shows and hides it as the control changes (engine/jig/sites/moves.js).
   */

import type { LayoutComponent } from './layout-types.ts';
import type { WidgetInstance } from './instance.svelte.ts';
import { SHOWS, showing } from './page-still.ts';

export interface Shown {
	/** Drawn at all. */
	drawn: boolean;
	/** Off: marked in Edit mode, hidden until the site's script shows it on a published page. */
	off: boolean;
	/** On a published page, the attributes the site's script reads (`data-jig-…`). */
	page?: Record<string, string>;
}

/** The controls each widget's components are shown by, worked out once per widget as published. */
const drivers = new WeakMap<object, Set<string>>();

function showingIn(inst: WidgetInstance): Set<string> {
	const def = inst.def;
	if (!def) return new Set();
	let got = drivers.get(def);
	if (!got) drivers.set(def, (got = showing(inst.components)));
	return got;
}

/** A control's or a shown component's name for the site's script: its scope's, as a Repeat's
    items and the widgets inside hold the same ids. */
const keyOf = (inst: WidgetInstance, id: string) => `${inst.scope}#${id}`;

export function shownOf(inst: WidgetInstance, c: LayoutComponent, edit: boolean): Shown {
	const off = inst.prop(c, 'visible') === false;
	if (edit) return { drawn: true, off };
	if (!inst.scope.startsWith('publish')) return { drawn: !off, off };
	const page: Record<string, string> = {};
	if (SHOWS.has(c.type) && showingIn(inst).has(c.id)) Object.assign(page, { 'data-jig-moves': 'shows', 'data-jig-control': keyOf(inst, c.id) });
	const b = c.props.visible;
	const by = b?.kind === 'control' ? inst.components.find((x) => x.id === b.component) : undefined;
	if (by && SHOWS.has(by.type)) {
		Object.assign(page, { 'data-jig-shown-by': keyOf(inst, by.id), ...(b?.equals !== undefined ? { 'data-jig-shown-is': b.equals } : {}) });
		return { drawn: true, off, page };
	}
	return { drawn: !off, off, page };
}

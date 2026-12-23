/* Wires between a dashboard's placements (docs/editors/dashboard/apps.md), as
   the engine's `dashboard_wires.py` keeps them: a placement's inputs bound to other placements'
   outputs (`placement` bindings), and what its events do to placements. Removing a placement
   takes its wires in the engine (Update Dashboard). */

import type { Binding } from '#lib/graph/bindings.ts';

/** What one of a placement's events does to a placement: runs something there (`do`: `run` on a
    form, `refresh` on a widget, an area widget's action) or sends `value` to its `input`. */
export interface WireAction {
	event: string;
	placement: string;
	do?: string;
	input?: string;
	value?: Binding;
}

/** What one of a placement's `event`s does, in order: the values it sends first, so what it
    runs reads them, then what it runs, each once. */
export function onEvent(actions: WireAction[], event: string): { sends: WireAction[]; runs: WireAction[] } {
	const mine = actions.filter((a) => a.event === event);
	const seen = new Set<string>();
	const runs = mine.filter((a) => {
		const k = `${a.placement}\n${a.do}`;
		if (a.do === undefined || seen.has(k)) return false;
		seen.add(k);
		return true;
	});
	return { sends: mine.filter((a) => a.input !== undefined), runs };
}

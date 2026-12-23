/* Which runs the user asked for, told as they end (docs/editors/window/tray.md#sounds), and which
   notices are those runs' outcomes, so each run is told once. Pure, for its tests. */

import type { RunSource } from './run-source.ts';

/** A run the user asked for: from an editor, a chat or a task. A chat's widget's data source
    isn't a reply: it's told as a dashboard's are. */
export const askedBy = (s: RunSource | undefined): boolean =>
	!s || s.kind === 'user' || (s.kind === 'chat' && !s.widget) || s.kind === 'task';

/** A notice that is the outcome of a run the user asked for (a task's failure, which its `notify`
    toasts): its run's end is told already, so the notice makes no sound or desktop notification
    of its own. A task that couldn't run has no run, and is told by its notice. */
export const toldAsEnded = (e: { outcome?: string; run?: string; origin?: RunSource }): boolean =>
	!!e.outcome && !!e.run && askedBy(e.origin);

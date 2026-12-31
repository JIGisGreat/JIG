/* How the stores' writes stand (docs/editors/window/saving-and-undo.md#saving): a record editor's
   header shows it (`writeState`), and `engine.svelte.ts`'s `engineCall` keeps it. */

/** A kind of record's writes: how many are under way, and whether the last one failed. */
export const writes = $state<Record<string, { pending: number; failed: boolean }>>({});

/** What each failed write marked, and how its kind stood before, for `forgiveWrite`. */
const marks = new Map<string, { error: unknown; was: boolean }>();

/** A write of `kind` has ended, with `error` when it failed. */
export function wrote(kind: string, ok: boolean, error: unknown): void {
	const w = writes[kind];
	if (ok) marks.delete(kind);
	else marks.set(kind, { error, was: w.failed });
	w.failed = !ok;
}

/** A failed write that leaves nothing unsaved, as a refused undo's: its kind is as before it. */
export function forgiveWrite(error: unknown): void {
	for (const [kind, mark] of marks) {
		if (mark.error !== error) continue;
		writes[kind].failed = mark.was;
		marks.delete(kind);
	}
}

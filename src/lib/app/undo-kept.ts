/* How many undo steps the window keeps (docs/editors/window/saving-and-undo.md#undo), and which
   are forgotten with something deleted for good, without the page, tested beside it
   (`undo-kept.test.ts`). */

/** What a step needs for this: the bytes it keeps to undo with. */
interface Sized {
	size?: number;
}

/** Steps kept, as Blender's default. */
export const UNDO_STEPS = 32;
/** The bytes the steps kept may hold, as Blender's Undo Memory Limit: the oldest are forgotten
    past it, the latest always kept. */
export const UNDO_MEMORY = 256 * 1024 * 1024;

/** The latest of `steps` that fit in `UNDO_STEPS` and `UNDO_MEMORY`. */
export function kept<T extends Sized>(steps: T[]): T[] {
	let from = Math.max(steps.length - UNDO_STEPS, 0);
	let held = 0;
	for (let i = steps.length - 1; i >= from; i--) {
		held += steps[i].size ?? 0;
		if (held > UNDO_MEMORY && i < steps.length - 1) {
			from = i + 1;
			break;
		}
	}
	return steps.slice(from);
}

/** What a step needs for forgetting: the keys of what it changed. */
interface About {
	about?: string | string[];
}

/** The keys a step made of `steps` is about: all of theirs, or none when none has one. */
export function aboutAll(steps: About[]): string[] | undefined {
	const keys = [...new Set(steps.flatMap((s) => (s.about === undefined ? [] : typeof s.about === 'string' ? [s.about] : s.about)))];
	return keys.length ? keys : undefined;
}

/** Whether a step changed what `key` names. */
export const isAbout = (step: About, key: string): boolean => (typeof step.about === 'string' ? step.about === key : !!step.about?.includes(key));

/** `steps` without those about `key`, and where Undo is among them now, given `at` before. */
export function forgotten<T extends About>(steps: T[], at: number, key: string): { steps: T[]; at: number } {
	return { steps: steps.filter((s) => !isAbout(s, key)), at: steps.slice(0, at).filter((s) => !isAbout(s, key)).length };
}

/** `steps` without `step`, one that can never be undone or redone, and where Undo is among them
    now, given `at` before. */
export function without<T>(steps: T[], at: number, step: T): { steps: T[]; at: number } {
	const i = steps.indexOf(step);
	return i < 0 ? { steps, at } : { steps: steps.toSpliced(i, 1), at: i < at ? at - 1 : at };
}

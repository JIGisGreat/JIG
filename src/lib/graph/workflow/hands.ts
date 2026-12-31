/* What the user's pointer and keys are doing, for open workflows' undo steps
   (docs/editors/window/saving-and-undo.md#whats-a-step). An edit becomes a step once it settles,
   but each operator is a step of its own, as in Blender, however quickly the next follows: a key
   or a press that starts one first closes the step under way. A drag or G is held open until it
   ends, and typing in a field isn't an operator, so each stays one step. */

import { typing } from '#lib/app/typing.ts';

/** Whether a pointer button is held: a drag becomes one undo step when it ends. */
let pressed = false;
/** Whether a move with no button held is under way (G): it becomes one undo step when it ends. */
let held = false;

export function holdSteps(on: boolean): void {
	held = on;
}

/** A button held or a move under way: an edit isn't a step until it ends. */
export const holding = (): boolean => pressed || held;

const closers = new Set<() => void>();

/** Call `close` as each operator starts; call what's returned to stop. */
export function onOperator(close: () => void): () => void {
	closers.add(close);
	return () => void closers.delete(close);
}

/** Keys that start nothing alone: Ctrl+H's step closes at H. */
const MODIFIERS = new Set(['Shift', 'Control', 'Alt', 'Meta', 'AltGraph', 'CapsLock', 'OS']);

function starts(): void {
	if (!holding()) for (const close of closers) close();
}

if (typeof window !== 'undefined') {
	// Captured on the window, so they come before what the key or press does.
	window.addEventListener('pointerdown', () => {
		starts();
		pressed = true;
	}, true);
	window.addEventListener('pointerup', () => (pressed = false), true);
	window.addEventListener('pointercancel', () => (pressed = false), true);
	window.addEventListener('keydown', (e) => {
		if (!MODIFIERS.has(e.key) && !typing(e)) starts();
	}, true);
}

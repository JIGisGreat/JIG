/* What makes a change on a wall display easy to take back (docs/editors/dashboard/wall-display.md),
   where people press things on a shared screen by accident: a toast after each step of the
   window's undo history naming it, with Undo (Redo after an undo), only the latest one shown;
   and deletes asking first. */

import { dismiss, toast } from '#lib/state/toast.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { history, type Happened, type Step } from '../undo.svelte.ts';

/** How long a step's toast stays: long enough to walk back to the screen. */
const SHOWN_FOR = 8000;

/** The delete being asked about, for the wall's confirm dialog. */
export const wallAsking = $state<{ title: string; answer: ((go: boolean) => void) | null }>({ title: '', answer: null });

/** Ask before a delete: the one thing's name, or how many. */
function ask(what: string | number): Promise<boolean> {
	wallAsking.answer?.(false);
	wallAsking.title = typeof what === 'number' ? t(['Delete {n} item?', 'Delete {n} items?'], { n: what }) : t('Delete “{name}”?', { name: what });
	return new Promise((done) => {
		wallAsking.answer = done;
	});
}

/** The confirm dialog's answer. */
export function answerWall(go: boolean): void {
	const answer = wallAsking.answer;
	wallAsking.answer = null;
	answer?.(go);
}

/** Show the toasts and ask before deletes while the wall is shown. Gives what stops them. */
export function followWallUndo(): () => void {
	let shown: string | null = null;
	const told = (step: Step, happened: Happened) => {
		if (shown) dismiss(shown);
		const back = happened === 'undo';
		// Its button acts only while the step is still the one it would undo or redo.
		const act = () => {
			if (back ? history.steps[history.at] === step : history.steps[history.at - 1] === step) void (back ? history.redo() : history.undo());
		};
		const message = back ? rpt('Undo {step}', { step: step.name }) : happened === 'redo' ? rpt('Redo {step}', { step: step.name }) : step.name;
		shown = toast.info(message, SHOWN_FOR, { label: back ? t('Redo') : t('Undo'), onclick: act });
	};
	const stop = history.watch(told);
	history.askBeforeDeleting(ask);
	return () => {
		stop();
		history.askBeforeDeleting(null);
		answerWall(false);
		if (shown) dismiss(shown);
	};
}

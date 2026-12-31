/* Global undo (docs/editors/window/saving-and-undo.md#undo): one history for the whole window, as
   in Blender. Ctrl+Z undoes the most recent change wherever it was made, Ctrl+Shift+Z redoes it,
   and Edit › Undo History jumps to any step.

   A step is a change the user made to their data: an edit to an open workflow (recorded by the
   workflow as its document before and after, `workflow.svelte.ts`), or an engine operation
   such as renaming a catalogue (recorded with the operation that reverses it). View state, runs,
   saving, and what workflows and agents do aren't steps. */

import { report, writesLanded } from './engine.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { aboutAll, forgotten, kept } from './undo-kept.ts';
import { playInteraction } from './sounds/player.ts';
import { typing, UNTYPED } from './typing.ts';

export interface Step {
	/** Shown in the history and when undone: "Move", "Rename Catalogue". */
	name: string;
	undo: () => void | Promise<void>;
	redo: () => void | Promise<void>;
	/** The workflow it changed, if it was an edit to one. */
	workflow?: string;
	/** What it changed, by key (`chat:<id>`), when that can be deleted without an undo step:
	    its steps are forgotten with it (`forgetAbout`). A step `together` made is about every
	    key its steps were. */
	about?: string | string[];
	/** Where, for the status bar when it's undone out of sight: the workflow's name. */
	where?: () => string | undefined;
	/** The bytes it keeps to undo with, when that's much: a spreadsheet's file as it was. */
	size?: number;
	/** It deleted something, which makes the *delete* sound as it's pushed
	    (docs/editors/window/tray.md#sounds). Every step that deletes says so: the name isn't read,
	    since a language puts its verb where it likes (`scripts/undo-steps.mjs` checks a step named
	    Delete). */
	deletes?: boolean;
}

/** How long an undo or redo goes, in milliseconds, before the status bar says it's under way. */
const SLOW = 400;

/** What a step did, for what follows the history (`watch`). */
export type Happened = 'push' | 'undo' | 'redo';

/** What asks before a delete where one must (a wall display,
    docs/editors/dashboard/wall-display.md): given the one thing's name, or how many, it resolves
    whether to go ahead. */
export type DeleteAsker = (what: string | number) => Promise<boolean>;

class History {
	/** Oldest first. `steps[at - 1]` is the step Undo undoes. */
	steps = $state.raw<Step[]>([]);
	at = $state(0);
	/** A short note in the status bar after an undo or redo. */
	message = $state<string | null>(null);
	/** What an undo or redo that's taking a while is doing, for the status bar until it's done. */
	working = $state<string | null>(null);
	private busy = false;
	private timer: ReturnType<typeof setTimeout> | undefined;
	/** The steps of the `together` call whose `run` is starting. */
	private gathering: Step[] | null = null;
	/** The steps of `together` calls that have ended: a step pushed into them late is its own. */
	private ended = new WeakSet<Step[]>();
	private watchers = new Set<(step: Step, happened: Happened) => void>();
	private asker: DeleteAsker | null = null;

	/** Where a step pushed now belongs: the `together` call starting, if one is. An operation
	    takes it before it waits, `const into = history.into`, and pushes its step there,
	    `history.push(step, into)`, so a step another area pushes meanwhile stays its own. */
	get into(): Step[] | null {
		return this.gathering;
	}

	push(step: Step, into: Step[] | null = this.gathering): void {
		// An open workflow's edits stay its own steps, which are forgotten with it.
		if (into && !this.ended.has(into) && !step.workflow) return void into.push(step);
		if (step.deletes) playInteraction('delete', 'delete');
		this.steps = kept([...this.steps.slice(0, this.at), step]);
		this.at = this.steps.length;
		this.tell(step, 'push');
	}

	/** Follow each step pushed to the history, undone or redone (a wall display's toast). Gives
	    what stops it. */
	watch(fn: (step: Step, happened: Happened) => void): () => void {
		this.watchers.add(fn);
		return () => void this.watchers.delete(fn);
	}

	private tell(step: Step, happened: Happened): void {
		for (const fn of this.watchers) fn(step, happened);
	}

	/** Have deletes ask first, or with null not; only a wall display does. */
	askBeforeDeleting(asker: DeleteAsker | null): void {
		this.asker = asker;
	}

	/** Whether a delete the user asked for may go ahead, asked of `askBeforeDeleting`'s asker where
	    there is one, with the one thing's name or how many; elsewhere, and inside `together`
	    (whose caller asks), at once. An operation takes `into` before it, as it waits. Undo and
	    redo never ask: they don't call it. */
	async mayDelete(what: string | number): Promise<boolean> {
		if (!this.asker || this.gathering) return true;
		return this.asker(what);
	}

	/** Make the changes `run` makes one step, as a change to everything selected is: undone
	    last first, redone in order, and put back as it was if one of them fails. `run` starts
	    every call before any waits (`Promise.all`, not a loop of `await`s), so each takes
	    `into` while it's set. If one fails, the steps made so far are still a step, and one
	    made after that is its own. */
	async together(name: string, run: () => Promise<unknown>): Promise<void> {
		const outer = this.gathering;
		const steps: Step[] = [];
		this.gathering = steps;
		let done: Promise<unknown>;
		try {
			done = run();
		} finally {
			this.gathering = outer;
		}
		try {
			await done;
		} finally {
			this.ended.add(steps);
			if (steps.length === 1) this.push(steps[0], outer);
			else if (steps.length > 1) {
				const undo = () => inTurn([...steps].reverse(), true);
				const size = steps.reduce((n, s) => n + (s.size ?? 0), 0);
				this.push({ name, undo, redo: () => inTurn(steps, false), size, deletes: steps.some((s) => s.deletes), about: aboutAll(steps) }, outer);
			}
		}
	}

	/** Call `fn` with `into` gathering, as `together`'s `run` is called: for a call made after
	    `run` has waited (New Catalogue… files what it made once it's made), given the `into` that
	    `run` took before it waited. */
	within<T>(into: Step[] | null, fn: () => T): T {
		const outer = this.gathering;
		this.gathering = into;
		try {
			return fn();
		} finally {
			this.gathering = outer;
		}
	}

	/** Forget the steps that changed something deleted for good (a chat), so Undo doesn't
	    reach past the delete to them. */
	forgetAbout(key: string): void {
		({ steps: this.steps, at: this.at } = forgotten(this.steps, this.at, key));
	}

	/** Forget the steps for a workflow that was closed. */
	forget(workflow: string): void {
		const before = this.steps.slice(0, this.at).filter((s) => s.workflow !== workflow).length;
		this.steps = this.steps.filter((s) => s.workflow !== workflow);
		this.at = before;
	}

	private say(text: string): void {
		this.message = text;
		clearTimeout(this.timer);
		this.timer = setTimeout(() => (this.message = null), 3000);
	}

	private async apply(step: Step, back: boolean): Promise<boolean> {
		const said = { step: step.name };
		const slow = setTimeout(() => (this.working = back ? rpt('Undoing {step}…', said) : rpt('Redoing {step}…', said)), SLOW);
		try {
			await (back ? step.undo() : step.redo());
		} catch (e) {
			const values = { step: step.name, error: e instanceof Error ? e.message : String(e) };
			report('warning', back ? rpt('Couldn\'t undo “{step}”: {error}', values) : rpt('Couldn\'t redo “{step}”: {error}', values));
			return false;
		} finally {
			clearTimeout(slow);
			this.working = null;
		}
		const where = step.where?.();
		if (where) this.say(back ? rpt('Undo {step} in “{where}”', { ...said, where }) : rpt('Redo {step} in “{where}”', { ...said, where }));
		else this.say(back ? rpt('Undo {step}', said) : rpt('Redo {step}', said));
		return true;
	}

	/** Undo and redo first wait for the engine writes under way, so a change whose step is
	    pushed when its request answers isn't passed over (B65). */
	async undo(): Promise<void> {
		if (this.busy) return;
		this.busy = true;
		try {
			await writesLanded();
			if (this.at === 0) return;
			const step = this.steps[this.at - 1];
			if (await this.apply(step, true)) {
				this.at--;
				playInteraction('undo', 'undo');
				this.tell(step, 'undo');
			}
		} finally {
			this.busy = false;
		}
	}

	async redo(): Promise<void> {
		if (this.busy) return;
		this.busy = true;
		try {
			await writesLanded();
			if (this.at >= this.steps.length) return;
			const step = this.steps[this.at];
			if (await this.apply(step, false)) {
				this.at++;
				playInteraction('undo', 'redo');
				this.tell(step, 'redo');
			}
		} finally {
			this.busy = false;
		}
	}

	/** Undo or redo until `to` steps are applied (Undo History). */
	async jump(to: number): Promise<void> {
		while (this.at > to) {
			const at = this.at;
			await this.undo();
			if (this.at === at) return;
		}
		while (this.at < to) {
			const at = this.at;
			await this.redo();
			if (this.at === at) return;
		}
	}
}

export const history = new History();

/** Undo or redo `steps` in order; if one fails, those done are put back, last first. */
async function inTurn(steps: Step[], back: boolean): Promise<void> {
	const done: Step[] = [];
	try {
		for (const s of steps) {
			await (back ? s.undo() : s.redo());
			done.push(s);
		}
	} catch (e) {
		for (const s of done.reverse()) await (back ? s.redo() : s.undo());
		throw e;
	}
}

/** Ctrl+Z undoes, Ctrl+Shift+Z and Ctrl+Y redo, unless a text field has the key; true when it
    was one of them. The window's keys and a wall display's. */
export function undoKey(e: KeyboardEvent): boolean {
	const key = e.key.toLowerCase();
	if (!(e.ctrlKey || e.metaKey) || e.altKey || (key !== 'z' && key !== 'y') || (typing(e) && !untyped(e))) return false;
	e.preventDefault();
	if (key === 'z' && !e.shiftKey) void history.undo();
	else void history.redo();
	return true;
}

export { typing };

/** Inputs with no undo of their own: Ctrl+Z after ticking a check box is the window's, and so is
    one in a field marked `data-window-undo` while it is (a tag field with nothing typed). */
const untyped = (e: KeyboardEvent) =>
	e.target instanceof HTMLInputElement && (UNTYPED.has(e.target.type) || e.target.dataset.windowUndo !== undefined);

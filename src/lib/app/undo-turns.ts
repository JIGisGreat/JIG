/* Undo and redo pressed while one runs wait their turn (docs/editors/window/saving-and-undo.md#how-it-works),
   as keys do in Blender, whose undo holds the window until it's done: each runs once those before
   it have, against the history as they left it, so three Ctrl+Z undo three steps in order. One
   that fails drops those waiting, which would undo from the wrong place. Without the page, tested
   beside it (`undo-turns.test.ts`). */

/** An undo, a redo or a jump: resolves whether it went, false when it failed. */
export type Turn = () => Promise<boolean>;

export class Turns {
	private waiting: { run: Turn; done: () => void }[] = [];
	private running = false;
	private changed: (waiting: number) => void;

	/** `changed` is told how many are waiting each time that changes. */
	constructor(changed: (waiting: number) => void = () => {}) {
		this.changed = changed;
	}

	/** How many wait behind the one running. */
	get count(): number {
		return this.waiting.length;
	}

	/** Whether one is running. */
	get busy(): boolean {
		return this.running;
	}

	/** Run `run` once those before it have; resolves once it has, or was dropped. */
	add(run: Turn): Promise<void> {
		return new Promise((done) => {
			this.waiting.push({ run, done });
			this.changed(this.waiting.length);
			if (!this.running) void this.next();
		});
	}

	/** Drop those waiting, and give how many there were. */
	drop(): number {
		const dropped = this.waiting;
		this.waiting = [];
		if (dropped.length) this.changed(0);
		for (const w of dropped) w.done();
		return dropped.length;
	}

	private async next(): Promise<void> {
		this.running = true;
		try {
			while (this.waiting.length) {
				const { run, done } = this.waiting.shift()!;
				this.changed(this.waiting.length);
				let went = false;
				try {
					went = await run();
				} catch {
					went = false;
				} finally {
					done();
				}
				if (!went) this.drop();
			}
		} finally {
			this.running = false;
		}
	}
}

/** Undo or redo a step at a time until `to` steps are applied (Undo History), stopping at one
    that fails, which gives false. A step added to the history meanwhile (`added` counts them)
    ends it, since `to` was a place in the history as it was: `once` is given `stale` to ask
    before it undoes or redoes, after any wait of its own. */
export async function jumpSteps(to: number, at: () => number, added: () => number, once: (back: boolean, stale: () => boolean) => Promise<boolean>): Promise<boolean> {
	const then = added();
	const stale = () => added() !== then;
	while (at() !== to && !stale()) {
		const was = at();
		if (!(await once(was > to, stale))) return false;
		if (at() === was) break;
	}
	return true;
}

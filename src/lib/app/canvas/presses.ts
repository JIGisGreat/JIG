/* A double-click on a canvas's window bar, outline or note (docs/editors/window/canvases.md).
   A press there starts a move, which takes the pointer, so a double-click is two presses close
   together rather than a `dblclick`. No runes, so `npm run test:editor` could test it. */

const AGAIN_MS = 400;

export class Presses {
	#pressed = 0;

	/** Whether this press is the second of a double-click; `on` whether it's where one counts. */
	twice(e: { timeStamp: number }, on = true): boolean {
		const again = on && e.timeStamp - this.#pressed < AGAIN_MS;
		this.#pressed = on && !again ? e.timeStamp : 0;
		return again;
	}
}

/* The Media Player's controls in full screen (docs/editors/video-player.md#full-screen): faded out
   as the area goes full screen, brought back by the pointer moving (or a key) and faded again
   once it's been still a while, unless it's over them. Outside full screen they're always shown. */

/** How long the pointer is still before the controls fade, in milliseconds. */
const STILL = 2500;

export class ControlsFade {
	/** The area is full screen. */
	full = $state(false);
	/** The pointer moved lately. */
	awake = $state(false);
	/** The pointer is over the controls, which keeps them. */
	over = false;
	private timer: ReturnType<typeof setTimeout> | undefined;

	/** The controls are faded out. */
	get faded(): boolean {
		return this.full && !this.awake;
	}

	/** The area is full screen or isn't: faded at first, until the pointer moves. Gives what
	    stops the timer, for an effect. */
	follow(full: boolean): () => void {
		this.full = full;
		this.awake = false;
		clearTimeout(this.timer);
		return () => this.stop();
	}

	/** The pointer moved over the area. */
	moved(e: PointerEvent): void {
		if (e.movementX || e.movementY) this.wake();
	}

	/** The pointer moved, or a key was pressed. */
	wake(): void {
		if (!this.full) return;
		this.awake = true;
		this.rest();
	}

	/** The pointer is over the controls or left them. */
	hold(over: boolean): void {
		this.over = over;
		if (over) clearTimeout(this.timer);
		else if (this.awake) this.rest();
	}

	private rest(): void {
		clearTimeout(this.timer);
		if (!this.over) this.timer = setTimeout(() => (this.awake = false), STILL);
	}

	stop(): void {
		clearTimeout(this.timer);
	}
}

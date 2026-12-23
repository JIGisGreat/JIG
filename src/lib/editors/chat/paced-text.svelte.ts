/* A reply's text as it streams, drawn at a pace that leaves the page free: each piece drew the
   whole reply's Markdown again, so a reply of a megabyte kept the page busy and typing in the
   composer waited 13 s (QA-158). The text is drawn again once the last drawing's time four times
   over has passed, at least a tenth of a second, and at once when it starts or is cleared. */

/** The shortest wait between drawings, in ms. */
const LEAST = 100;
/** How many times the last drawing's time to wait, so drawing takes at most a fifth of it. */
const SPACING = 4;

export class PacedText {
	/** The text to draw. */
	value = $state('');
	#next = '';
	#timer: ReturnType<typeof setTimeout> | undefined;
	/** How long the last drawing took, in ms: from the change to the frame after it. */
	#cost = 0;

	/** The text as it now is. */
	set(text: string): void {
		this.#next = text;
		if (!text || !this.value) {
			clearTimeout(this.#timer);
			this.#timer = undefined;
			this.#draw();
		} else if (this.#timer === undefined && text !== this.value) {
			this.#timer = setTimeout(() => {
				this.#timer = undefined;
				this.#draw();
			}, Math.max(LEAST, SPACING * this.#cost));
		}
	}

	#draw(): void {
		if (this.#next === this.value) return;
		const start = performance.now();
		this.value = this.#next;
		requestAnimationFrame(() => (this.#cost = performance.now() - start));
	}

	/** Stops waiting, when what shows it goes. */
	stop(): void {
		clearTimeout(this.#timer);
		this.#timer = undefined;
	}
}

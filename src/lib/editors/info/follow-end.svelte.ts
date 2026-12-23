/* A list that follows its end while scrolled there (docs/editors/info.md): Info's log and a
   container's output alike. Only the user scrolling up stops it, and scrolling back to the end
   starts it again. Rows measured as they're drawn change the list's height, and with it where
   the end is, with scrolls of their own: those never stop it, or a long log stopped short of its
   newest entries. So a scroll up counts as the user's only while the height stays what it was. */

export class FollowEnd {
	list = $state<HTMLDivElement>();
	/** What's drawn in it: as it's measured, the end moves, so it's followed again. */
	drawn = $state<HTMLDivElement>();
	#at_end = true;
	#last_top = 0;
	#last_height = 0;

	follow = (): void => {
		if (this.list && this.#at_end) this.list.scrollTop = this.list.scrollHeight;
	};

	/** Follow once the rows have changed, after they're drawn. */
	changed(): void {
		requestAnimationFrame(this.follow);
	}

	/** From an `$effect`: followed again as what's drawn and the area change size. */
	observe(): (() => void) | undefined {
		if (!this.drawn || !this.list) return;
		// Followed a frame later: scrolling inside the callback can resize what's observed.
		let frame = 0;
		const resized = new ResizeObserver(() => {
			cancelAnimationFrame(frame);
			frame = requestAnimationFrame(this.follow);
		});
		resized.observe(this.drawn);
		resized.observe(this.list);
		return () => {
			cancelAnimationFrame(frame);
			resized.disconnect();
		};
	}

	scrolled = (): void => {
		const list = this.list;
		if (!list) return;
		if (list.scrollHeight - list.scrollTop - list.clientHeight < 24) this.#at_end = true;
		else if (list.scrollTop < this.#last_top && list.scrollHeight === this.#last_height) this.#at_end = false;
		this.#last_top = list.scrollTop;
		this.#last_height = list.scrollHeight;
	};
}

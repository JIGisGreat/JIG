/* The lines a container's output was given lately, to tell one given again from one that's new
   (docs/editors/info.md#a-containers-output), as the engine's `logs.Seen` does: the history read
   and the stream followed overlap by a few seconds. A duplicate is the same time, stream and
   text; one stamped earlier than the latest is new all the same, since Docker stamps stdout and
   stderr apart and sends them as they come. Each is kept while within `window` seconds of the
   latest time, at most `most` of them; a line with no time is always new. */

/** Seconds from Docker's time, as the engine gives it (always as wide), to the nanosecond's
    first digits a double holds. */
export function secondsOf(at: string): number {
	return Date.parse(`${at.slice(0, 19)}Z`) / 1000 + Number(`0.${at.slice(20, 29) || '0'}`);
}

export class SeenLines {
	#keys = new Set<string>();
	#order: { at: number; key: string }[] = [];
	#head = 0;
	#latest = -Infinity;

	readonly window: number;
	readonly most: number;

	constructor(window: number, most = 50_000) {
		this.window = window;
		this.most = most;
	}

	get size(): number {
		return this.#keys.size;
	}

	/** Whether the line is new, kept as seen if so. */
	fresh(stream: string, at: string, text: string): boolean {
		if (!at) return true;
		const key = `${at}\u0000${stream}\u0000${text}`;
		if (this.#keys.has(key)) return false;
		const t = secondsOf(at);
		this.#keys.add(key);
		this.#order.push({ at: t, key });
		if (t > this.#latest) this.#latest = t;
		const cutoff = this.#latest - this.window;
		while (this.#head < this.#order.length && (this.#order.length - this.#head > this.most || this.#order[this.#head].at < cutoff)) {
			this.#keys.delete(this.#order[this.#head++].key);
		}
		if (this.#head > 1024 && this.#head * 2 > this.#order.length) {
			this.#order = this.#order.slice(this.#head);
			this.#head = 0;
		}
		return true;
	}
}

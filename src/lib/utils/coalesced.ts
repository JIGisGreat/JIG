/* A read that a burst of announcements asks for many times, made once (H133). */

/** `read` called at most once at a time: asked while it runs, it runs once more after it ends,
    however many times it was asked meanwhile, so the last read starts after the last ask and
    what it reads is current. A thousand workflows imported ask for the saved list a thousand
    times; it's read twice. Gives the promise of the read that answers this ask. */
export function coalesced(read: () => Promise<void>): () => Promise<void> {
	let running: Promise<void> | null = null;
	let again: Promise<void> | null = null;
	const ask = (): Promise<void> => {
		if (!running) {
			const done = (running = read().finally(() => (running = null)));
			return done;
		}
		const next = () => ((again = null), ask());
		again ??= running.then(next, next);
		return again;
	};
	return ask;
}

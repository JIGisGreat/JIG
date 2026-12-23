/* A search asked of the engine as typing settles, of which only the answer for the latest text
   counts (the Chat editor's Browse, docs/editors/chat/chat-editor.md): an earlier one answering
   late is ignored, and clearing the text drops what was found. No runes, tested beside it. */

export interface LatestSearch {
	/** Search for `text` once typing settles; empty clears at once. */
	search: (text: string) => void;
	/** Stop waiting: what's asked answers to no one. */
	stop: () => void;
}

/** `ask` asks for the text trimmed, and `take` is given the answer only while it's the latest
    asked for; `clear` is called when the text is cleared. */
export function latestSearch<A>(ask: (query: string) => Promise<A | null | undefined>, take: (query: string, answer: A) => void, clear: () => void, settle = 250): LatestSearch {
	let asked = 0;
	let timer: ReturnType<typeof setTimeout> | undefined;
	const stop = () => {
		clearTimeout(timer);
		asked++;
	};
	return {
		search(text) {
			stop();
			const mine = asked;
			const query = text.trim();
			if (!query) return clear();
			timer = setTimeout(async () => {
				const answer = await ask(query);
				if (answer != null && mine === asked) take(query, answer);
			}, settle);
		},
		stop
	};
}

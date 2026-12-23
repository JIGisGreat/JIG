/* A node's description laid out for the sidebar's Node tab
   (docs/editors/node-editor/header-and-sidebar.md#toolbar-and-sidebar): docstrings come wrapped at
   the source's line length, so lines are joined into paragraphs, and a long one is led by its first
   sentence, the rest folded. */

/** Shown whole, unfolded, when it's one paragraph this short. */
const SHORT = 200;

/** Its paragraphs, each on one line: a blank line parts them, a single line break doesn't. */
export function paragraphs(text: string): string[] {
	return text
		.split(/\n\s*\n/)
		.map((p) => p.replace(/\s*\n\s*/g, ' ').trim())
		.filter(Boolean);
}

/** What's shown under the node's title: all of a short description, else its first sentence, and
    whether there's more to read (the folded Description). */
export function lead(text: string): { lead: string; more: boolean } {
	const ps = paragraphs(text);
	if (!ps.length) return { lead: '', more: false };
	if (ps.length === 1 && ps[0].length <= SHORT) return { lead: ps[0], more: false };
	return { lead: firstSentence(ps[0]), more: true };
}

// A sentence ends at . ! or ? before a space and a capital, outside `code` (`{price:.2f}`).
function firstSentence(p: string): string {
	const end = /[.!?](?=\s+[A-Z(`])/g;
	for (let m = end.exec(p); m; m = end.exec(p)) {
		if ((p.slice(0, m.index).match(/`/g)?.length ?? 0) % 2 === 0) return p.slice(0, m.index + 1);
	}
	return p;
}

/** Text and `code` in turn, so the panel draws code in its own face. */
export function spans(text: string): { code: boolean; text: string }[] {
	return text.split('`').map((t, i) => ({ code: i % 2 === 1, text: t })).filter((s) => s.text);
}

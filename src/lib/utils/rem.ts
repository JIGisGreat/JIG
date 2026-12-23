/* The root font size in pixels, what a rem is, read once for each Resolution Scale put on the
   page (docs/editors/preferences/interface.md). Reading it with `getComputedStyle` makes the
   browser work out the page's style first, which while an editor is being drawn was the whole
   page's again for each toolbar and sidebar drawn (E116). */

let kept: { inline: string; px: number } | null = null;

/** A rem in pixels: worked out again only once the root's own font size (the scale) changes. */
export function remPx(): number {
	const inline = document.documentElement.style.fontSize;
	if (kept?.inline !== inline) kept = { inline, px: parseFloat(getComputedStyle(document.documentElement).fontSize) || 16 };
	return kept.px;
}

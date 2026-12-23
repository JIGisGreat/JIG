/** A Word or LibreOffice document as the engine gives it, the HTML Convert Document writes
    (docs/editors/document-viewer.md#word-and-libreoffice-documents), cleaned before it's shown:
    only the elements and attributes that writer makes are kept, so nothing in it can run, fetch
    or style the window. Its own style is left out, as the viewer draws it in the theme. A
    picture is kept only when it's in the page (`data:`); one on the web is its words. A link
    goes to the web or mail, in a new tab. */

const KEPT = new Set([
	'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'blockquote', 'pre', 'code', 'hr', 'ul', 'ol', 'li',
	'table', 'thead', 'tbody', 'tr', 'th', 'td', 'a', 'br', 'em', 'strong', 'del', 'img'
]);

const PICTURE = /^data:image\/(png|jpeg|gif|webp);base64,/i;
const LINK = /^(https?:|mailto:)/i;

/** The document's body as nodes for the page, from the engine's HTML. */
export function cleanDocument(html: string): DocumentFragment {
	// DOMParser's document runs no scripts and loads nothing.
	const parsed = new DOMParser().parseFromString(html, 'text/html');
	const out = document.createDocumentFragment();
	// An explicit stack, as a document's nesting has no limit.
	const stack: [Node, Node][] = [];
	for (const child of [...parsed.body.childNodes].reverse()) stack.push([child, out]);
	while (stack.length) {
		const [node, into] = stack.pop()!;
		if (node.nodeType === Node.TEXT_NODE) {
			into.appendChild(document.createTextNode(node.textContent ?? ''));
			continue;
		}
		if (!(node instanceof Element)) continue;
		const tag = node.localName;
		if (tag === 'script' || tag === 'style' || tag === 'template') continue;
		const made = kept(node, tag);
		if (made) into.appendChild(made);
		const holder = made instanceof Element ? made : made ? null : into;
		if (holder) for (const child of [...node.childNodes].reverse()) stack.push([child, holder]);
	}
	return out;
}

/** The element as it's kept, without its children; its words for a picture that isn't kept; or
    null when only its children are. */
function kept(node: Element, tag: string): Element | Text | null {
	if (!KEPT.has(tag)) return null;
	if (tag === 'img') {
		const src = node.getAttribute('src') ?? '';
		const alt = node.getAttribute('alt') ?? '';
		if (!PICTURE.test(src)) return document.createTextNode(alt);
		const img = document.createElement('img');
		img.src = src;
		img.alt = alt;
		img.loading = 'lazy';
		img.decoding = 'async';
		return img;
	}
	const el = document.createElement(tag);
	if (tag === 'a') {
		const href = (node.getAttribute('href') ?? '').trim();
		if (!LINK.test(href)) return null;
		el.setAttribute('href', href);
		el.setAttribute('target', '_blank');
		el.setAttribute('rel', 'noopener noreferrer');
	}
	if (tag === 'ol' && /^\d+$/.test(node.getAttribute('start') ?? '')) el.setAttribute('start', node.getAttribute('start')!);
	return el;
}

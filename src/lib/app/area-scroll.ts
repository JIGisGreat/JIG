/* An area keeps its place (docs/editors/window/workspaces.md#areas): where each of its scrolling
   parts was scrolled to, kept for the session as Blender keeps an area's view per workspace, and
   put back when the area is drawn again: its workspace left and come back to, maximized and
   restored, a canvas's window back in view. View state, kept here and never sent to the engine or
   saved with the layout; an editor that keeps its view in its area's state (the Node Editor's, the
   Image Viewer's zoom and pan) keeps it there.

   A scrolled element is known by its tag and classes and which of those it is in the area, so
   nothing in an editor names it (one without a class isn't kept). Its content may come a moment after the area is drawn (a text
   read from the engine), so putting it back is tried each frame until it holds, for a few
   seconds at most, and stops as soon as the user scrolls, clicks or types there. An area inside
   it (a dashboard's area widget) keeps its own. */

type Place = { top: number; left: number };

/** Each area's places, by `area:type`, then by the element's key. */
const kept = new Map<string, Map<string, Place>>();
/** Each element's key, worked out once. */
const keys = new WeakMap<Element, string>();

/** How long putting a place back is tried, and how long it must hold to be done, in ms. */
const TRYING = 4000;
const HOLDS = 300;

// State classes come and go: they don't name an element.
const STATE = /^(is|has)-/;

function classes(el: Element): string[] {
	return [...el.classList].filter((c) => !STATE.test(c)).sort();
}

/** The elements in the area like `el` (its tag and classes), outside any area inside it. */
function alike(root: HTMLElement, tag: string, names: string[]): Element[] {
	const selector = tag + names.map((c) => `.${CSS.escape(c)}`).join('');
	const same = (e: Element) => classes(e).join(' ') === names.join(' ') && e.closest('[data-area]') === root;
	return [...root.querySelectorAll(selector)].filter(same);
}

function keyOf(root: HTMLElement, el: Element): string {
	let key = keys.get(el);
	if (key === undefined) {
		const names = classes(el);
		key = `${el.tagName}.${names.join('.')}#${alike(root, el.tagName, names).indexOf(el)}`;
		keys.set(el, key);
	}
	return key;
}

function find(root: HTMLElement, key: string): Element | undefined {
	const [, tag, names, nth] = /^([^.]+)\.(.*)#(-?\d+)$/.exec(key) ?? [];
	if (!tag) return undefined;
	return alike(root, tag, names ? names.split('.') : [])[Number(nth)];
}

/** Keep where the area's parts are scrolled, and put it back as it's drawn again. An attachment
    on the area's element: `{@attach keepScroll(area.id, area.type)}`. */
export function keepScroll(area: string, type: string) {
	return (root: HTMLElement) => {
		const id = `${area}:${type}`;
		const places = kept.get(id) ?? new Map<string, Place>();
		kept.set(id, places);
		const owed = new Map(places);

		// Kept as it's scrolled, a frame at a time.
		const moved = new Set<Element>();
		let frame = 0;
		const note = () => {
			frame = 0;
			for (const el of moved) {
				if (!el.isConnected) continue;
				const key = keyOf(root, el);
				if (el.scrollTop || el.scrollLeft) places.set(key, { top: el.scrollTop, left: el.scrollLeft });
				else places.delete(key);
			}
			moved.clear();
		};
		const scrolled = (e: Event) => {
			const el = e.target;
			// One without a class would be looked for among every element of its tag: left out.
			if (!(el instanceof Element) || !el.classList.length || el.closest('[data-area]') !== root) return;
			moved.add(el);
			frame ||= requestAnimationFrame(note);
		};

		// Put back, each frame, until each holds or the user takes over.
		const began = performance.now();
		let held = 0;
		let putting = owed.size ? requestAnimationFrame(put) : 0;
		function put(now: number) {
			putting = 0;
			let all = true;
			for (const [key, at] of owed) {
				const el = find(root, key);
				if (!el) { all = false; continue; }
				if (Math.abs(el.scrollTop - at.top) > 1) el.scrollTop = at.top;
				if (Math.abs(el.scrollLeft - at.left) > 1) el.scrollLeft = at.left;
				if (Math.abs(el.scrollTop - at.top) > 1 || Math.abs(el.scrollLeft - at.left) > 1) all = false;
			}
			held = all ? held || now : 0;
			if (now - began < TRYING && !(held && now - held >= HOLDS)) putting = requestAnimationFrame(put);
		}
		const taken = (e: Event) => {
			if (!putting || (e.target as Element | null)?.closest?.('[data-area]') !== root) return;
			cancelAnimationFrame(putting);
			putting = 0;
		};

		root.addEventListener('scroll', scrolled, { capture: true, passive: true });
		for (const type of ['wheel', 'pointerdown', 'keydown', 'touchstart']) root.addEventListener(type, taken, { capture: true, passive: true });
		return () => {
			root.removeEventListener('scroll', scrolled, { capture: true });
			for (const type of ['wheel', 'pointerdown', 'keydown', 'touchstart']) root.removeEventListener(type, taken, { capture: true });
			if (frame) cancelAnimationFrame(frame);
			note();
			if (putting) cancelAnimationFrame(putting);
			frame = putting = 0;
		};
	};
}

/* The interactions' sounds (docs/editors/window/tray.md#sounds), off by default: what the user
   does, heard by one set of listeners on the window while Interactions is on, and none while it's
   off, never a listener of a component's own. A press of a button, a tab, a menu's item or a link
   (`click`, so a key's press too), a switch or a check box turned (its state as the click reaches
   it), a menu, pop-over or dialog opened or closed (the design system's pop-ups are put straight
   on the page's body, `utils/portal.ts`, so one observer of the body's children sees them), and
   the pointer coming onto a control, at most once every 80 ms. Undo, redo and deleting are heard
   where they happen (`undo.svelte.ts`), and a node's drag and a link's snap in the node editor
   (`graph/canvas/placing.ts`, `EditorCanvas.svelte`). Its effects also fetch the chosen pack's
   sounds again as another is chosen: the events' always, the interactions' while they're heard.
   Imported once by the window. */

import { untrack } from 'svelte';
import { OVERLAYS } from '#lib/utils/overlay_open.ts';
import { interfacePrefs } from '../interface.svelte.ts';
import { playInteraction, preload, preloadEvents } from './player.ts';
import { interactionHeard, INTERACTION_SOUNDS, INTERACTIONS } from './prefs.ts';

const TOGGLES = 'input[type="checkbox"], [role="switch"], [role="checkbox"], [role="menuitemcheckbox"]';
const PRESSES = 'button, [role="button"], a[href], [role="menuitem"], [role="menuitemradio"], [role="tab"], [role="option"], input[type="radio"], summary';
const CONTROLS = `${TOGGLES}, ${PRESSES}`;
/** The pointer onto another control this soon makes no sound (ms): the player's own gap for the
    same sound again, so a hover it would leave out doesn't hold back the next. */
const HOVER_EVERY = 80;

const control = (e: Event): Element | null => (e.target instanceof Element ? e.target.closest(CONTROLS) : null);

function clicked(e: MouseEvent): void {
	const el = control(e);
	if (!el || el.matches(':disabled, [aria-disabled="true"]')) return;
	if (!el.matches(TOGGLES)) return playInteraction('press', 'press');
	// A check box has turned already as its click is sent; another control says what it was.
	const on = el instanceof HTMLInputElement ? el.checked : el.getAttribute('aria-checked') !== 'true';
	const isSwitch = el.getAttribute('role') === 'switch' || el.classList.contains('switch-input');
	playInteraction('toggle', isSwitch ? (on ? 'toggle-on' : 'toggle-off') : on ? 'check' : 'uncheck');
}

let hoveredAt = -Infinity;
let hovered: Element | null = null;

function over(e: PointerEvent): void {
	if (e.pointerType === 'touch' || e.timeStamp - hoveredAt < HOVER_EVERY || !interactionHeard(interfacePrefs.sounds, 'hover')) return;
	const el = control(e);
	if (el === hovered) return;
	hovered = el;
	if (!el) return;
	hoveredAt = e.timeStamp;
	playInteraction('hover', 'hover');
}

/** What the body is given when a pop-up opens: each pop-up's own panel. */
const isOverlay = (n: Node) => n instanceof Element && n.matches(OVERLAYS);

const overlays = typeof MutationObserver === 'undefined' ? null : new MutationObserver((changes) => {
	let opened = false;
	let closed = false;
	for (const c of changes) {
		for (const n of c.addedNodes) opened ||= isOverlay(n);
		for (const n of c.removedNodes) closed ||= isOverlay(n);
	}
	// One that replaces another (a submenu's) is heard opening.
	if (opened) playInteraction('menu', 'open');
	else if (closed) playInteraction('menu', 'close');
});

function listen(): () => void {
	window.addEventListener('click', clicked, true);
	window.addEventListener('pointerover', over, true);
	overlays?.observe(document.body, { childList: true });
	return () => {
		window.removeEventListener('click', clicked, true);
		window.removeEventListener('pointerover', over, true);
		overlays?.disconnect();
	};
}

if (typeof window !== 'undefined') {
	$effect.root(() => {
		// Settings are replaced whole as any changes, so each effect follows only what decides it,
		// and a step of the volume runs none of them. `preload` reads the pack only once the player
		// has started, so it's read here and the calls are untracked.
		const pack = $derived(interfacePrefs.sounds.pack);
		const heard = $derived(interfacePrefs.sounds.interactions && !interfacePrefs.sounds.mute);
		$effect(() => {
			void pack;
			untrack(preloadEvents);
		});
		$effect(() => {
			void pack;
			if (heard) untrack(() => preload(INTERACTIONS.flatMap((k) => INTERACTION_SOUNDS[k])));
		});
		$effect(() => {
			if (heard) return listen();
		});
	});
}

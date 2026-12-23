/* The top bar's strip of workspace tabs as a whole (docs/editors/window/workspaces.md#workspaces):
   whether tabs are scrolled past either end (faded there, and the overflow list offered while any
   is), that list, and the arrow keys between tabs, the strip being one Tab stop. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { page_rtl } from '#lib/utils/popup_style.ts';
import { focusTabbed } from '#lib/utils/one_tab_stop.ts';
import { layout, workspaceName } from './layout.svelte.ts';

export class TabStrip {
	/** Which ends of the strip have tabs scrolled past them. */
	past = $state({ start: false, end: false });
	readonly #strip: () => HTMLElement | undefined;

	constructor(strip: () => HTMLElement | undefined) {
		this.#strip = strip;
		// Measured again as the tabs change: added, renamed, another shown.
		$effect(() => {
			void layout.workspaces.map((w) => w.name).join('\u0000');
			void layout.active;
			if (this.#strip()) requestAnimationFrame(this.measure);
		});
	}

	measure = (): void => {
		const strip = this.#strip();
		if (!strip) return;
		const by = Math.abs(strip.scrollLeft), room = strip.scrollWidth - strip.clientWidth;
		const now = { start: by > 1, end: by < room - 1 };
		if (now.start !== this.past.start || now.end !== this.past.end) this.past = now;
	};

	/** An attachment on the strip: measured as it's resized or scrolled. */
	watch = (el: HTMLElement): (() => void) => {
		const seen = new ResizeObserver(this.measure);
		seen.observe(el);
		el.addEventListener('scroll', this.measure, { passive: true });
		return () => {
			seen.disconnect();
			el.removeEventListener('scroll', this.measure);
		};
	};

	/** The overflow list: every workspace, the one shown checked. */
	listed = (): MenuButtonItem[] =>
		layout.workspaces.map((ws) => ({
			id: ws.id,
			label: workspaceName(ws),
			icon: ws.home ? 'lucide:house' : (ws.icon ?? 'lucide:layout-dashboard'),
			checked: ws.id === layout.active,
			onclick: () => {
				layout.active = ws.id;
			}
		}));

	/** The tabs are one Tab stop, the one shown: the arrow keys go between them and Home and End
	    to the first and last. True when the key was one of those. */
	arrows(e: KeyboardEvent): boolean {
		// Only once the tabs were reached by keyboard: a tab clicked keeps focus, and the keys
		// then go to the area under the pointer, as every shortcut does (Home in a node editor).
		if (!focusTabbed()) return false;
		const tabs = [...(this.#strip()?.querySelectorAll<HTMLElement>('.tb-tab') ?? [])];
		const at = tabs.indexOf(e.currentTarget as HTMLElement);
		const forward = page_rtl() ? 'ArrowLeft' : 'ArrowRight', back = page_rtl() ? 'ArrowRight' : 'ArrowLeft';
		const to = e.key === forward ? at + 1 : e.key === back ? at - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : null;
		if (to === null || !tabs.length) return false;
		e.preventDefault();
		e.stopPropagation();
		tabs[(to + tabs.length) % tabs.length].focus();
		return true;
	}
}

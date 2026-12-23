/* Dragging onto the top bar's workspace tabs (docs/editors/window/workspaces.md#workspaces): a tab
   dragged between two lands there, a line showing the gap (E35), and a saved workspace dragged from
   the Resource Manager is added as a tab (docs/editors/window/workspaces.md#saved-workspaces). */

import { layout, moveWorkspace } from './layout.svelte.ts';
import { addSavedWorkspace, WORKSPACE_DRAG_TYPE } from './saved-workspaces.svelte.ts';

export class TabDrag {
	/** The tab being dragged, by its workspace's id. */
	dragged: string | null = null;
	/** The gap a dragged tab would land in, before the tab at that index (the length for after
	    the last), shown as a line; null where dropping wouldn't move it. */
	landing = $state<number | null>(null);

	/** The gap under the pointer: before the first tab whose middle is right of it. */
	#gap(e: DragEvent): number | null {
		const from = layout.workspaces.findIndex((w) => w.id === this.dragged);
		if (from < 0) return null;
		const tabs = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>('[data-at]')];
		const over = tabs.find((t) => { const r = t.getBoundingClientRect(); return e.clientX < r.left + r.width / 2; });
		const gap = over ? Number(over.dataset.at) : layout.workspaces.length;
		const first = layout.workspaces[0]?.home ? 1 : 0;
		return gap < first || gap === from || gap === from + 1 ? null : gap;
	}

	over = (e: DragEvent): void => {
		if (e.dataTransfer?.types.includes(WORKSPACE_DRAG_TYPE)) {
			e.preventDefault();
			e.dataTransfer.dropEffect = 'copy';
			return;
		}
		if (!this.dragged) return;
		e.preventDefault();
		this.landing = this.#gap(e);
	};

	drop = (e: DragEvent): void => {
		const saved = e.dataTransfer?.getData(WORKSPACE_DRAG_TYPE);
		if (saved) {
			e.preventDefault();
			addSavedWorkspace(saved);
			return;
		}
		if (!this.dragged) return;
		e.preventDefault();
		const gap = this.#gap(e);
		const from = layout.workspaces.findIndex((w) => w.id === this.dragged);
		if (gap !== null) moveWorkspace(this.dragged, gap > from ? gap - 1 : gap);
		this.end();
	};

	/** Off the strip, not onto one of its tabs. */
	leave = (e: DragEvent): void => {
		if (!(e.currentTarget as HTMLElement).contains(e.relatedTarget as Node | null)) this.landing = null;
	};

	end = (): void => {
		this.dragged = null;
		this.landing = null;
	};
}

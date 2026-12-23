/* The Layout Editor's selected components (docs/editors/layout-editor/the-editor.md): the
   toolbar's rows, a folded container's components hidden, selected as any list's are
   (app/picking.svelte.ts) from the toolbar or the canvas, and what acts on them, from the
   right-click, the toolbar's buttons and the keys (./component-menu.ts). One for each editor,
   made as it sets up. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { nextAfter } from '#lib/app/select-many.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { componentMenu, deleteComponents } from './component-menu.ts';
import { componentItems } from './add-menu.ts';
import { describe, holds } from './components.ts';
import { nestable } from './nesting.ts';
import { onPage } from './page-marks.ts';
import { addComponent, ancestors, duplicateComponents, setVisible, shownRows, type LayoutInfo, type LayoutSpace } from './layouts.svelte.ts';

export class ComponentSelection {
	readonly #space: LayoutSpace;
	readonly #shown: () => LayoutInfo | undefined;
	readonly #select: (id: string | null) => void;

	/** `select` shows one in the sidebar. */
	constructor(space: LayoutSpace, shown: () => LayoutInfo | undefined, select: (id: string | null) => void) {
		this.#space = space;
		this.#shown = shown;
		this.#select = select;
		this.folded = $derived(new Set(space.folded ?? []));
		this.rows = $derived.by(() => {
			const w = shown();
			return w ? shownRows(w.components, this.folded) : [];
		});
		this.order = $derived(this.rows.map((r) => r.c.id));
		this.pk = new Picking(space, () => this.order, select);
	}

	folded: ReadonlySet<string>;
	/** In a Page drawn in its Web Template, the slot clicked last, by name: what's added with
	    nothing selected fills it (docs/library/sites/building-a-site.md#slots). */
	slot = $state<string | null>(null);
	/** The toolbar's rows, what's inside a folded container left out. */
	rows: ReturnType<typeof shownRows>;
	order: string[];
	readonly pk: Picking;

	#unfold(ids: string[]) {
		if (ids.some((id) => this.folded.has(id))) this.#space.folded = [...this.folded].filter((f) => !ids.includes(f));
	}

	/** Open the containers it's in, so the toolbar shows it. */
	reveal(id: string): void {
		const w = this.#shown();
		if (w) this.#unfold(ancestors(w.components, id));
	}

	/** Open a container's components in the toolbar (what's dropped into it is shown). */
	unfold(id: string): void {
		this.#unfold([id]);
	}

	/** Fold or open a container's components in the toolbar; what it hides isn't selected any
	    more, and it is if the one shown was. */
	fold(id: string): void {
		const was = this.folded.has(id);
		this.#space.folded = was ? [...this.folded].filter((f) => f !== id) : [...this.folded, id];
		if (was) return;
		const still = new Set(this.order);
		const kept = this.pk.chosen.filter((k) => still.has(k));
		if (kept.length < this.pk.chosen.length) this.pk.choose(kept.length ? kept : [id], still.has(this.#space.selected ?? '') ? undefined : id);
	}

	/** A click on a component, in the toolbar or on the canvas. */
	click(e: MouseEvent | KeyboardEvent, id: string): void {
		// One the toolbar hides (clicked on the canvas) is shown, so it's in the order.
		this.reveal(id);
		this.pk.click(e, id);
	}

	/** Add one: inside the one shown when it's a container (opened, to show it), else after it. */
	async add(type: string, widget?: string): Promise<void> {
		const w = this.#shown();
		if (!w) return;
		this.#space.edit = true;
		const at = this.#space.selected;
		if (at && holds(w.components.find((c) => c.id === at))) this.#unfold([at]);
		const id = await addComponent(w, type, at, widget, this.slot);
		this.reveal(id);
		this.pk.choose([id], id);
	}

	readonly #actions = {
		add: (kind: string, widget?: string) => void this.add(kind, widget),
		duplicate: () => void this.duplicate(),
		removed: (gone: string[]) => {
			const next = nextAfter(this.order, gone);
			this.pk.clear();
			this.#select(next);
		}
	};

	/** What acts on the selected. */
	items(): MenuButtonItem[] {
		const w = this.#shown();
		return w ? componentMenu(w, this.pk.chosen, this.#actions) : [];
	}

	/** The Add menu's items: inside or after the one shown. */
	addItems(): MenuButtonItem[] {
		const w = this.#shown();
		return componentItems(this.#actions.add, w ? nestable(w) : [], onPage(w), w?.type === 'web_template');
	}

	/** Duplicate (Shift+D): the copies selected, as Blender's are. */
	async duplicate(): Promise<void> {
		const w = this.#shown();
		if (!w || !this.pk.chosen.length) return;
		const made = await duplicateComponents(w, this.pk.chosen);
		if (!made.length) return;
		made.forEach((id) => this.reveal(id));
		this.pk.choose(made, made[made.length - 1]);
	}

	/** H hides the selected; Alt+H shows every hidden one (`all`). */
	hide(all: boolean): void {
		const w = this.#shown();
		if (w && (all || this.pk.chosen.length)) void setVisible(w, all ? null : this.pk.chosen);
	}

	/** X and Delete. */
	remove(): void {
		const w = this.#shown();
		if (w && this.pk.chosen.length) deleteComponents(w, this.pk.chosen, this.#actions.removed);
	}

	/** Esc, Alt+A, and a click on empty space: nothing selected, so Add puts one at the end. */
	none(): void {
		this.pk.clear();
		this.#select(null);
	}

	/** Right-click on a component (it alone, unless it's selected, then what acts on them all), or
	    (null) the toolbar's space around them: Add, at the end. */
	menu(e: MouseEvent, id: string | null): void {
		const w = this.#shown();
		if (!w) return;
		e.preventDefault();
		e.stopPropagation();
		if (id === null) {
			this.none();
			return openContextMenu(e.clientX, e.clientY, this.addItems(), t('Add'), true);
		}
		this.reveal(id);
		this.pk.under(id);
		const title = this.pk.many ? t(['{n} component', '{n} components'], { n: this.pk.chosen.length }) : describe(w.components.find((c) => c.id === id)?.type ?? '').label;
		openContextMenu(e.clientX, e.clientY, this.items(), title);
	}
}

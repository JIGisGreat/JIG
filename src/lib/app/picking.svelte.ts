/* Selecting many in a list that shows one of them beside it
   (docs/editors/window/area-header.md#selecting-many), as every such list does: the Automations,
   Tasks, Database, Widget, Agents, Skills and Prompts editors' and the Chats list. The one shown is
   the area's `selected` (or what `shown` says), what else is selected its `picked`, and
   `select-many.ts` decides what a click, a box and Select All select. One for each list, made as
   its component sets up. */

import { choosing, pick, shownWith } from './select-many.ts';

export interface PickingSpace {
	selected: string | null;
	picked?: string[];
}

export class Picking {
	readonly #space: PickingSpace;
	readonly #order: () => string[];
	readonly #show: (key: string) => void;
	readonly #shown: () => string | null | undefined;
	/** The last one clicked, where a Shift+click's range starts. */
	#anchor: string | null = null;

	/** `order`: the keys as shown. `show`: show that one beside the list (by default, set
	    `selected`). `shown`: the one shown, where that isn't `selected` (the first, while none
	    is). */
	constructor(
		space: PickingSpace,
		order: () => string[],
		show?: (key: string) => void,
		shown?: () => string | null | undefined
	) {
		this.#space = space;
		this.#order = order;
		this.#show = show ?? ((key) => { space.selected = key; });
		this.#shown = shown ?? (() => space.selected);
		space.picked ??= [];
		this.chosen = $derived(shownWith(space.picked ?? [], this.#shown(), order()));
		this.marked = $derived(new Set(this.chosen));
		this.many = $derived(this.chosen.length > 1);
	}

	/** What's selected, in order, the one shown among them. */
	chosen: string[];
	marked: ReadonlySet<string>;
	/** More than one is selected: what acts on the selection takes them all. */
	many: boolean;

	/** Select `keys`, showing `key` (the one clicked) if it's among them. */
	choose(keys: string[], key?: string): void {
		this.#space.picked = keys;
		const next = choosing(keys, this.#shown(), key);
		if (next) this.#show(next);
	}

	click(e: MouseEvent | KeyboardEvent, key: string): void {
		const got = pick(e, key, this.#order(), { keys: this.chosen, anchor: this.#anchor ?? this.#shown() ?? null });
		this.#anchor = got.anchor;
		this.choose(got.keys, key);
	}

	/** A: every one shown; Alt+A or a click on empty space: only the one shown. */
	selectAll(all: boolean): void {
		const shown = this.#shown();
		this.choose(all ? this.#order() : shown ? [shown] : []);
	}

	/** Right-click: the one under the pointer, alone unless it's selected. */
	under(key: string): void {
		if (!this.marked.has(key)) this.choose([key], key);
	}

	/** Only the one shown, as Up and Down leave it. */
	clear(): void {
		this.#space.picked = [];
	}
}

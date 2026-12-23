/* Autocomplete's suggesting: the options matching what's typed (or every one, from its toggle),
   whether its panel shows and where, the option the arrow keys are on, and picking one.
   Autocomplete.svelte makes one per field, given its props, and draws the field. */

import { ranked } from '#lib/utils/search.ts';
import { clickedIn } from '#lib/utils/clicked_in.ts';
import type { AutocompleteOption } from './Autocomplete.svelte';

/** What the field was given, read through getters so it follows them. */
export interface AutocompleteProps {
	readonly options:         AutocompleteOption[];
	value:                    string;
	readonly max_suggestions: number;
	readonly compact:         boolean;
	readonly toggle:          boolean;
	readonly loading:         boolean;
	readonly message:         string | undefined;
	readonly onchange?:       (value: string) => void;
	readonly onselect?:       (option: AutocompleteOption) => void;
	readonly onopen?:         () => void;
}

export class AutocompleteState {
	open = $state(false);
	// Opened from the toggle (or arrow keys): list everything until the user types.
	show_all = $state(false);
	active = $state(-1);
	panel_style = $state('');
	// What the user is typing, until they pick or leave the field. Otherwise the field shows the
	// value, as its option's label when it has one (a prompt's name rather than its key).
	typed = $state<string | null>(null);
	field_el: HTMLElement | undefined = $state();
	input_el: HTMLInputElement | undefined = $state();
	panel_el: HTMLElement | undefined = $state();

	readonly #p: AutocompleteProps;

	constructor(p: AutocompleteProps) {
		this.#p = p;
	}

	readonly text: string = $derived.by(() => this.typed ?? this.#p.options.find((o) => o.value === this.#p.value)?.label ?? this.#p.value);

	readonly filtered: AutocompleteOption[] = $derived.by(() =>
		this.show_all
			? this.#p.options
			: this.text.trim().length === 0
				? []
				: ranked(this.#p.options.filter((o) => !o.note), this.text, (o) => [o.label ?? o.value]).slice(0, this.#p.max_suggestions)
	);

	readonly visible: boolean = $derived.by(() => this.open && (this.filtered.length > 0 || this.show_all || this.#p.loading || !!this.#p.message));

	#position(): void {
		if (!this.field_el) return;
		const r  = this.field_el.getBoundingClientRect();
		const vh = window.innerHeight;
		const below = r.bottom + 8 + Math.min(Math.max(this.filtered.length, 1), this.#p.max_suggestions) * 40;
		const vert = below > vh && r.top > vh / 2
			? `bottom:${vh - r.top + 4}px`
			: `top:${r.bottom + 4}px`;
		const width = this.#p.compact ? `min-width:${r.width}px;max-width:min(28rem, calc(100vw - 2rem))` : `width:${r.width}px`;
		this.panel_style = `left:${r.left}px;${vert};${width}`;
	}

	openAll(): void {
		this.show_all = true;
		this.active = -1;
		this.#position();
		this.open = true;
		this.#p.onopen?.();
	}

	/** The field focused: its matches again, if it has text. */
	focus(): void {
		if (!this.text.trim() || !this.filtered.length) return;
		this.#position();
		this.open = true;
	}

	input(e: Event): void {
		const p = this.#p;
		const typed = (e.target as HTMLInputElement).value;
		this.typed = typed;
		// Passed on as typed: read back, a value the parent doesn't bind can still be the old one.
		p.value = typed;
		p.onchange?.(typed);
		this.active = -1;
		this.show_all = false;
		if (p.value.trim()) {
			this.#position();
			// Options still being fetched for this text open it too, to show them once they come.
			this.open = this.filtered.length > 0 || !!p.loading;
		} else {
			this.open = false;
		}
	}

	select(opt: AutocompleteOption): void {
		if (opt.note) return;
		if (opt.action) {
			this.typed = null;
			this.close();
			opt.action();
			return;
		}
		const p = this.#p;
		this.typed = null;
		p.value = opt.value;
		p.onchange?.(opt.value);
		p.onselect?.(opt);
		this.close();
		this.input_el?.focus();
	}

	clear(): void {
		this.#p.value = '';
		this.typed = null;
		this.close();
		this.#p.onchange?.('');
		this.input_el?.focus();
	}

	close(): void {
		this.open = false;
		this.show_all = false;
		this.active = -1;
	}

	/** The toggle: every option, or closed if they're showing. */
	toggleAll(): void {
		// Read before focusing: focus opens the filtered list, which would read as open.
		const shown = this.visible;
		this.input_el?.focus();
		if (shown) this.close();
		else this.openAll();
	}

	keydown(e: KeyboardEvent): void {
		if (!this.visible) {
			if (this.#p.toggle && e.key === 'ArrowDown') {
				e.preventDefault();
				this.openAll();
			}
			return;
		}
		const n = this.filtered.length;
		if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && this.filtered.some((o) => !o.note)) {
			e.preventDefault();
			// Notes are passed over: they can't be picked.
			const step = e.key === 'ArrowDown' ? 1 : -1;
			let i = this.active;
			do i = (i + step + n) % n;
			while (this.filtered[i].note);
			this.active = i;
		} else if (e.key === 'Enter' && this.active >= 0) {
			e.preventDefault();
			this.select(this.filtered[this.active]);
		} else if (e.key === 'Escape') {
			e.preventDefault();
			this.close();
		}
	}

	blur(e: FocusEvent): void {
		const related = e.relatedTarget as Node | null;
		if (this.panel_el?.contains(related)) return;
		this.close();
		this.#settle();
	}

	// Typing an option's label exactly (and only one has it) picks it; any other text stays the
	// value as typed.
	#settle(): void {
		const p = this.#p;
		if (this.typed === null) return;
		const t = this.typed.trim().toLowerCase();
		this.typed = null;
		if (p.options.some((o) => o.value === p.value)) return;
		const named = p.options.filter((o) => !o.note && !o.action && o.label?.toLowerCase() === t);
		if (named.length === 1) {
			p.value = named[0].value;
			p.onchange?.(named[0].value);
		}
	}

	// Some surfaces (canvases) keep focus where it is when pressed, so blur alone misses them.
	outside(e: PointerEvent): void {
		if (this.open && !clickedIn(e, this.field_el, this.panel_el)) this.close();
	}
}

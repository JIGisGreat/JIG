/* What a Chat editor's conversation draws and where its view is
   (docs/editors/chat/chat-editor.md#conversation). A long chat draws its latest messages, and more
   as the reader scrolls up toward them: drawing all of the 200 a page loads took a third of a
   second. It follows the conversation down while it grows, unless the reader scrolled up; more than
   two screens up, the composer's button jumps back to the latest message (`far`). ChatEditor.svelte
   makes one per area and gives it to ChatThread.svelte. */

import { tick, untrack } from 'svelte';
import type { ChatMessage } from './types.ts';
import { reduced } from '#lib/components/motion.svelte.ts';

/** How many messages are drawn at first, and how many more each time. */
const STEP = 40;

export class ThreadScroll {
	/** The scrolling element. */
	el: HTMLDivElement | undefined = $state();
	/** Near the latest message: the view follows the conversation down. */
	following = $state(true);
	/** More than two screens up from the latest message. */
	far = $state(false);

	// The first drawn is kept by its id, so new messages below, or a page loaded above, don't
	// move it.
	#first = $state<string | null>(null);
	#growing = false;
	#jumping = false;
	readonly #shown: () => ChatMessage[];

	/** `shown` is the messages a person reads, in order. */
	constructor(shown: () => ChatMessage[]) {
		this.#shown = shown;
	}

	/** Where the drawn messages start among those shown. */
	readonly from: number = $derived.by(() => {
		const shown = this.#shown();
		const at = this.#first ? shown.findIndex((m) => m.id === this.#first) : -1;
		return at >= 0 ? at : Math.max(0, shown.length - STEP);
	});

	readonly drawn: ChatMessage[] = $derived.by(() => (this.from ? this.#shown().slice(this.from) : this.#shown()));

	/** Keeps the first drawn by its id; an effect calls it. */
	pin(): void {
		const first = this.drawn[0]?.id ?? null;
		if (first !== untrack(() => this.#first)) this.#first = first;
	}

	/** Draw more messages above, keeping what's in view where it is. */
	async drawEarlier(): Promise<void> {
		const { el } = this;
		if (!el || this.#growing || !this.from) return;
		this.#growing = true;
		const from_bottom = el.scrollHeight - el.scrollTop;
		this.#first = this.#shown()[Math.max(0, this.from - STEP)].id;
		await tick();
		if (this.el) this.el.scrollTop = this.el.scrollHeight - from_bottom;
		this.#growing = false;
	}

	#measure(): void {
		const { el } = this;
		if (!el) return;
		const below = el.scrollHeight - el.scrollTop - el.clientHeight;
		this.following = below < 60;
		this.far = below > 2 * el.clientHeight;
	}

	scrolled(): void {
		this.#measure();
		if (this.#jumping && this.following) void this.#landed();
		if (this.el && this.el.scrollTop < this.el.clientHeight && this.from) void this.drawEarlier();
	}

	/** The conversation grew: down to it while following. */
	grew(): void {
		if (this.following && this.el) void tick().then(() => this.el && (this.el.scrollTop = this.el.scrollHeight));
		else void tick().then(() => this.#measure());
	}

	/** Another chat: from its latest message. */
	reset(): void {
		this.following = true;
		this.far = false;
		this.#jumping = false;
		this.#first = null;
	}

	/** Follow the conversation down again, as after sending. */
	follow(): void {
		this.following = true;
	}

	/** Scrolls down to the latest message, and once there draws only the latest 40 again: dropping
	    the rest first would move the view under the reader. */
	jumpToLatest(): void {
		if (!this.el) return;
		this.#jumping = true;
		if (reduced()) void this.#landed();
		else this.el.scrollTo({ top: this.el.scrollHeight, behavior: 'smooth' });
	}

	async #landed(): Promise<void> {
		this.#jumping = false;
		this.#first = null;
		await tick();
		if (this.el) this.el.scrollTop = this.el.scrollHeight;
	}
}

/* A Video Sequencer's sequence (docs/editors/sequencer.md), one per area's component: the sequence
   open for the file shown (`open-sequence.svelte.ts`, shared with every area showing it: what
   it holds, its clock and its media), and the selection (strips, or a cross-dissolve), kept in the area as Blender keeps it
   in the scene. Edits are `sequence-edits.ts`'s. */

import { untrack } from 'svelte';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { join, joinKey, leave, type OpenSequence } from './open-sequence.svelte.ts';
import { idlePlayer, type SequencePlayer } from './sequence-player.svelte.ts';
import { sequencerSpace, type SequencerSpace } from './sequencer-space.svelte.ts';
import { withLinked, type SequenceInfo, type Strip } from './strips.ts';

export class Sequencer {
	/** The sequence open for the file shown, shared with every area showing it. */
	doc = $state.raw<OpenSequence | null>(null);
	private readonly key = joinKey();

	/** The file shown, alone, so joining follows only it. */
	private shown = $derived(this.space.path);
	picked = $derived(new Set(this.space.selected));
	active = $derived(this.info?.strips.find((s) => s.id === this.space.active) ?? null);
	/** The cross-dissolve chosen, which strips chosen put aside. */
	transition = $derived(this.info?.transitions.find((x) => x.id === this.space.transition) ?? null);

	constructor(readonly area: AreaLeaf) {}

	/** The area's state for it, made the first time. */
	get space(): SequencerSpace {
		return sequencerSpace(this.area);
	}

	get path(): string | null {
		return this.space.path;
	}

	get info(): SequenceInfo | null {
		return this.doc?.info ?? null;
	}

	get error(): string {
		return this.doc?.error ?? '';
	}

	/** Its clock, shared; an idle one while nothing's shown. */
	get player(): SequencePlayer {
		return this.doc?.player ?? idlePlayer;
	}

	/** Show the file the area's state names, joining the sequence open for it. Call from an
	    effect: returns what leaves it. */
	attach(): (() => void) | undefined {
		const path = this.shown;
		if (!path) {
			this.doc = null;
			return;
		}
		const key = this.key;
		// Only the path is followed: joining reads and writes the open sequence's own state.
		untrack(() => { this.doc = join(path, key, this.space); });
		return () => leave(path, key);
	}

	/** Read the sequence shown again. */
	load(): Promise<void> {
		return this.doc?.load() ?? Promise.resolve();
	}

	/** An edit's answer, the sequence as it is now. */
	put(info: SequenceInfo | null): void {
		this.doc?.put(info);
	}

	/** The selection keeps only strips still there, however the sequence changed. */
	prune(info: SequenceInfo | null): void {
		if (!info) return;
		const ids = new Set(info.strips.map((s) => s.id));
		if (this.space.selected.some((id) => !ids.has(id))) this.space.selected = this.space.selected.filter((id) => ids.has(id));
		if (this.space.active && !ids.has(this.space.active)) this.space.active = null;
		if (this.space.transition && !info.transitions.some((x) => x.id === this.space.transition)) this.space.transition = null;
	}

	// ── The selection ────────────────────────────────────────────────────────

	strip(id: string): Strip | undefined {
		return this.info?.strips.find((s) => s.id === id);
	}

	/** Select strips, with those linked unless `alone`, adding to the selection with `extend`. */
	select(ids: string[], { extend = false, alone = false } = {}): void {
		const strips = this.info?.strips ?? [];
		const chosen = alone ? new Set(ids) : withLinked(strips, ids);
		const next = extend ? new Set([...this.space.selected, ...chosen]) : chosen;
		this.space.selected = [...next];
		this.space.transition = null;
		if (ids.length) this.space.active = ids[ids.length - 1];
	}

	/** A click on a cross-dissolve: it alone is chosen, as Blender selects an effect strip. */
	chooseTransition(id: string): void {
		this.space.selected = [];
		this.space.active = null;
		this.space.transition = id;
	}

	/** Shift+click: a strip and those linked added, or taken away when it's selected. */
	toggle(id: string): void {
		if (!this.picked.has(id)) return this.select([id], { extend: true });
		const off = withLinked(this.info?.strips ?? [], [id]);
		this.space.selected = this.space.selected.filter((x) => !off.has(x));
		if (this.space.active && off.has(this.space.active)) this.space.active = null;
	}

	selectAll(): void {
		this.space.transition = null;
		this.space.selected = (this.info?.strips ?? []).map((s) => s.id);
	}

	selectNone(): void {
		this.space.selected = [];
		this.space.active = null;
		this.space.transition = null;
	}

	invert(): void {
		this.space.transition = null;
		this.space.selected = (this.info?.strips ?? []).filter((s) => !this.picked.has(s.id)).map((s) => s.id);
	}

	/** The selected strips, or the active one. */
	chosen(): string[] {
		return this.space.selected.length ? this.space.selected : this.space.active ? [this.space.active] : [];
	}
}

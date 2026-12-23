/* A Timeline's state (docs/editors/timeline.md), one per area's component: the sequence it shows,
   open for every area showing it (`../sequencer/open-sequence.svelte.ts`: what it holds, its
   clock and its media), frames to pixels at the area's zoom and scroll, the markers selected,
   and the gestures, Blender's Timeline's: a press or drag anywhere but on a marker moves the
   playhead (snapped to steps in steps), a marker is clicked to select it (Shift adds or takes
   away) and dragged or moved with G, the wheel zooms about the pointer, Ctrl+wheel and the middle
   button pan, Alt+wheel steps frames. A marker moved snaps to cuts, the playhead, the range's
   ends, other markers and, in steps, steps, while Snapping is on (Ctrl the other way). */

import { untrack } from 'svelte';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { join, joinKey, leave, type OpenSequence } from '../sequencer/open-sequence.svelte.ts';
import { moveMarkers } from '../sequencer/sequence-edits.ts';
import { idlePlayer, type SequencePlayer } from '../sequencer/sequence-player.svelte.ts';
import { clockOf, cuts, snapped, type Marker, type SequenceInfo } from '../sequencer/strips.ts';
import { MAX_ZOOM, MIN_ZOOM } from '../sequencer/timeline-view.svelte.ts';
import { nearestStep, stepsIn } from './time-units.ts';
import { timelineShown, timelineSpace, type TimelineSpace } from './timeline-space.svelte.ts';

const SNAP_PX = 8;
const DRAG_PX = 3;

type Drag =
	| { kind: 'scrub' }
	| { kind: 'pan'; x0: number; scroll: number }
	| { kind: 'markers'; ids: Set<string>; x0: number; frames: number; grab: boolean; started: boolean; marker: string | null };

export class Timeline {
	doc = $state.raw<OpenSequence | null>(null);
	private readonly key = joinKey();
	drag = $state<Drag | null>(null);
	/** The marker being renamed in place (F2, a double-click). */
	renaming = $state<string | null>(null);
	width = $state(0);
	/** Where the lane starts, in client pixels, and the pointer was last, for G. */
	left = 0;
	pointer = { x: 0, y: 0 };
	root: HTMLElement | undefined;

	constructor(readonly area: AreaLeaf) {}

	get space(): TimelineSpace {
		return timelineSpace(this.area);
	}

	/** The sequence shown: the area's own when pinned, else the Sequencer's used last. */
	get path(): string | null {
		return timelineShown(this.space);
	}

	get info(): SequenceInfo | null {
		return this.doc?.info ?? null;
	}

	get player(): SequencePlayer {
		return this.doc?.player ?? idlePlayer;
	}

	/** Join the sequence shown. Call from an effect: returns what leaves it. */
	attach(): (() => void) | undefined {
		const path = this.shown;
		if (!path) {
			this.doc = null;
			return;
		}
		const key = this.key;
		// Only the path is followed: joining reads and writes the open sequence's own state.
		untrack(() => {
			const space = this.space;
			// Followed, it's the one shown next time too.
			if (space.path !== path) {
				space.path = path;
				space.selected = [];
				space.active = null;
			}
			this.doc = join(path, key, space);
		});
		return () => leave(path, key);
	}

	/** The selection keeps only markers still there. */
	prune(info: SequenceInfo | null): void {
		if (!info) return;
		const ids = new Set(info.markers.map((m) => m.id));
		if (this.space.selected.some((id) => !ids.has(id))) this.space.selected = this.space.selected.filter((id) => ids.has(id));
		if (this.space.active && !ids.has(this.space.active)) this.space.active = null;
	}

	/** The sequence shown, alone, so joining follows only it. */
	private shown = $derived(this.path);
	picked = $derived(new Set(this.space.selected));
	active = $derived(this.info?.markers.find((m) => m.id === this.space.active) ?? null);
	clock = $derived(clockOf(this.info));

	x = (frame: number) => (frame - this.space.scroll) * this.space.zoom;
	frameAt = (clientX: number) => this.space.scroll + (clientX - this.left) / this.space.zoom;
	private snapping = (e: { ctrlKey: boolean }) => this.space.snap !== e.ctrlKey;

	view = $derived({ from: this.space.scroll, to: this.space.scroll + this.width / Math.max(this.space.zoom, 1e-6) });

	/** Each marker where it's drawn: where it is, or where a move would put it. */
	markers = $derived.by(() => {
		const d = this.drag;
		return (this.info?.markers ?? []).map((m) => (d?.kind === 'markers' && d.started && d.ids.has(m.id) ? { ...m, frame: m.frame + d.frames, moving: true } : { ...m, moving: false }));
	});

	// ── Selecting ────────────────────────────────────────────────────────────

	select(ids: string[], extend = false): void {
		this.space.selected = extend ? [...new Set([...this.space.selected, ...ids])] : ids;
		if (ids.length) this.space.active = ids[ids.length - 1];
	}

	toggle(id: string): void {
		if (!this.picked.has(id)) return this.select([id], true);
		this.space.selected = this.space.selected.filter((x) => x !== id);
		if (this.space.active === id) this.space.active = null;
	}

	selectAll(): void {
		this.space.selected = (this.info?.markers ?? []).map((m) => m.id);
	}

	selectNone(): void {
		this.space.selected = [];
		this.space.active = null;
	}

	/** The markers selected, or the active one. */
	chosen(): string[] {
		return this.space.selected.length ? this.space.selected : this.space.active ? [this.space.active] : [];
	}

	// ── Pressing ─────────────────────────────────────────────────────────────

	private measure(): void {
		const lane = this.root?.querySelector('.tl-ruler');
		if (lane) this.left = lane.getBoundingClientRect().left;
	}

	private scrubbed(e: PointerEvent): number {
		const at = this.frameAt(e.clientX);
		return this.space.units === 'steps' && this.snapping(e) ? nearestStep(at, this.clock) : Math.floor(at);
	}

	/** A press on the ruler or the body: the playhead goes there and follows, or the middle pans. */
	press(e: PointerEvent): void {
		if (this.drag?.kind === 'markers' && this.drag.grab) return;
		this.measure();
		if (e.button === 1) {
			e.preventDefault();
			this.drag = { kind: 'pan', x0: e.clientX, scroll: this.space.scroll };
		} else if (e.button === 0) {
			if (!this.info) return;
			this.player.pause();
			this.player.toFrame(this.scrubbed(e));
			this.drag = { kind: 'scrub' };
		} else return;
		(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
	}

	/** A press on a marker: selects it (Shift adds or takes away) and a drag moves the selection. */
	pressMarker(e: PointerEvent, m: Marker): void {
		if (e.button !== 0 || this.drag?.kind === 'markers') return;
		e.stopPropagation();
		this.measure();
		const picked = this.picked.has(m.id);
		if (e.shiftKey) this.toggle(m.id);
		else if (!picked) this.select([m.id]);
		else this.space.active = m.id;
		if (!this.picked.has(m.id)) return;
		(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
		this.drag = { kind: 'markers', ids: new Set(this.chosen()), x0: e.clientX, frames: 0, grab: false, started: false, marker: picked && !e.shiftKey ? m.id : null };
	}

	/** A press on the markers' row away from one: none selected, unless Shift. */
	pressMarkerRow(e: PointerEvent): void {
		if (e.button !== 0 || (this.drag?.kind === 'markers' && this.drag.grab)) return;
		e.stopPropagation();
		if (!e.shiftKey) this.selectNone();
	}

	/** G: move the markers selected with the pointer until a click or Enter (Esc puts them back). */
	grab(): void {
		const ids = this.chosen();
		if (!ids.length) return;
		this.measure();
		this.drag = { kind: 'markers', ids: new Set(ids), x0: this.pointer.x, frames: 0, grab: true, started: true, marker: null };
	}

	moveTo(e: PointerEvent): void {
		this.pointer = { x: e.clientX, y: e.clientY };
		const d = this.drag;
		if (!d) return;
		if (d.kind === 'scrub') this.player.toFrame(this.scrubbed(e));
		else if (d.kind === 'pan') this.space.scroll = d.scroll - (e.clientX - d.x0) / this.space.zoom;
		else {
			if (!d.started && Math.abs(e.clientX - d.x0) < DRAG_PX) return;
			d.started = true;
			const info = this.info;
			if (!info) return;
			const mine = info.markers.filter((m) => d.ids.has(m.id));
			const by = Math.round((e.clientX - d.x0) / this.space.zoom);
			d.frames = this.snapping(e) ? snapped(by, mine.map((m) => m.frame), this.targets(info, d.ids), SNAP_PX / this.space.zoom) : by;
			d.frames = Math.max(d.frames, -Math.min(...mine.map((m) => m.frame)));
		}
	}

	private targets(info: SequenceInfo, moving: Set<string>): number[] {
		const out = [...cuts(info.strips), this.player.frame, info.start, info.end, ...info.markers.filter((m) => !moving.has(m.id)).map((m) => m.frame)];
		if (this.space.units === 'steps') out.push(...stepsIn(this.view.from, this.view.to, this.clock, SNAP_PX / this.space.zoom));
		return out;
	}

	release(): void {
		const d = this.drag;
		this.drag = null;
		if (d?.kind !== 'markers') return;
		if (!d.started) {
			// A click on a marker of several selected selects it alone.
			if (d.marker) this.select([d.marker]);
			return;
		}
		if (d.frames) void moveMarkers(this, [...d.ids], d.frames);
	}

	cancel(): boolean {
		if (!this.drag) return false;
		this.drag = null;
		return true;
	}

	// ── The view ─────────────────────────────────────────────────────────────

	wheel(e: WheelEvent): void {
		this.measure();
		if (e.altKey) {
			this.player.step(e.deltaY > 0 ? 1 : -1);
		} else if (e.ctrlKey || e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) {
			this.space.scroll += (e.deltaX || e.deltaY) / this.space.zoom / 2;
		} else {
			const at = this.frameAt(e.clientX);
			this.space.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, this.space.zoom * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
			this.space.scroll = at - (e.clientX - this.left) / this.space.zoom;
		}
		e.preventDefault();
	}

	/** Home: the sequence's range fitted, a little room either side. */
	frameAll(): void {
		const info = this.info;
		if (!info || !this.width) return;
		const length = Math.max(info.end - info.start, 10);
		this.space.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, (this.width * 0.9) / length));
		this.space.scroll = info.start - (this.width * 0.05) / this.space.zoom;
	}

	zoomBy(step: number): void {
		const mid = this.space.scroll + this.width / 2 / this.space.zoom;
		this.space.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, this.space.zoom * step));
		this.space.scroll = mid - this.width / 2 / this.space.zoom;
	}
}

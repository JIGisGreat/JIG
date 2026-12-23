/* The Sequencer's channels as they're looked at and handled (docs/editors/sequencer.md#the-channels),
   one per area's component: frames to pixels at the area's zoom and scroll, the strips drawn
   where a drag would put them, and the gestures, Blender's: a press selects (Shift adds or takes
   away, Alt leaves the linked out), a drag moves the selection or trims a strip by its handle,
   G moves it with the pointer until a click, a drag on nothing selects a box, a press in the
   ruler scrubs, the wheel zooms about the pointer, Ctrl+wheel and the middle button pan, and
   Ctrl+middle-drag zooms, along for time and up and down for the channels' height. A move
   or a trim snaps to the strips' ends and the playhead while Snapping is on (Ctrl the other
   way), and to steps in steps, as the playhead scrubbed does; one that would overlap is drawn dashed, and Change Strips shuffles it to the channels above, as Blender's G is.
   With the toolbar's Blade, a press on a strip cuts it, and those linked, at the frame under the
   pointer, snapped as a move is, a line showing where. A press on a cross-dissolve's upper half
   chooses it, its lower half left to the strips' handles. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { changeStrips, moveStrips, splitStrips } from './sequence-edits.ts';
import type { SequencePlayer } from './sequence-player.svelte.ts';
import type { Sequencer } from './sequencer.svelte.ts';
import { clockOf, collides, isPicture, moved, snapped, snapTargets, trimmed, withLinked, type SequenceInfo, type Strip } from './strips.ts';
import { nearestStep, stepsIn } from '../timeline/time-units.ts';
import { MAX_CHANNEL, MIN_CHANNEL } from './sequencer-space.svelte.ts';

/** How near, in pixels, a dragged edge snaps. */
const SNAP_PX = 8;
/** How far the pointer goes before a press is a drag. */
const DRAG_PX = 3;
export const MIN_ZOOM = 0.02;
export const MAX_ZOOM = 64;
/** Pixels dragged with Ctrl+middle for twice or half the zoom. */
const ZOOM_PX = 100;

const clamp = (v: number, low: number, high: number) => Math.min(high, Math.max(low, v));

type Drag =
	| { kind: 'move'; ids: Set<string>; x0: number; c0: Row | null; frames: number; channels: number; grab: boolean; started: boolean; strip: string | null; narrow: boolean }
	| { kind: 'trim'; strip: Strip; side: 'start' | 'end'; x0: number; frames: number }
	| { kind: 'box'; x0: number; y0: number; x1: number; y1: number; extend: boolean; started: boolean }
	| { kind: 'scrub' }
	| { kind: 'pan'; x0: number; scroll: number }
	| { kind: 'zoom'; x0: number; y0: number; at: number; zoom: number; channel: number };

/** A strip as it's drawn: where it is, or where the drag would put it. */
export interface Drawn {
	strip: Strip;
	channel: number;
	start: number;
	length: number;
	/** Frames into its file at its start, as a trim would leave it. */
	offset: number;
	moving: boolean;
	/** A move or trim that overlaps and would be shuffled up. */
	shuffles: boolean;
}

/** The row of a section's channel: `V2`, `A1`. */
export const rowKey = (picture: boolean, channel: number) => `${picture ? 'V' : 'A'}${channel}`;

/** A channel's row: its section and number. */
interface Row {
	picture: boolean;
	channel: number;
}

export class TimelineView {
	drag = $state<Drag | null>(null);
	/** The channels' element, which the component gives. */
	root: HTMLElement | undefined;
	/** The lanes' width and where they start, in client pixels. */
	width = $state(0);
	left = 0;
	/** Where the pointer was last, for G. */
	pointer = { x: 0, y: 0 };
	/** Where the Blade would cut, while it's over the lanes. */
	blade = $state<number | null>(null);

	constructor(private sq: Sequencer) {}

	get space() {
		return this.sq.space;
	}

	private get player(): SequencePlayer {
		return this.sq.player;
	}

	/** What a move or trim snaps to: strips' ends, the playhead, the start, and in steps the
	    steps in view. */
	private targets(info: SequenceInfo, moving: Set<string>): number[] {
		const out = snapTargets(info, moving, this.player.frame);
		if (this.space.units !== 'steps') return out;
		const { from, to } = this.view;
		return [...out, ...stepsIn(from, to, clockOf(info), SNAP_PX / this.space.zoom)];
	}

	/** The frame under the pointer for the playhead: on a step, in steps while snapping. */
	private scrubbed(e: PointerEvent): number {
		const f = Math.floor(this.frameAt(e.clientX));
		const info = this.sq.info;
		return info && this.space.units === 'steps' && this.snapping(e) ? nearestStep(this.frameAt(e.clientX), clockOf(info)) : f;
	}

	x = (frame: number) => (frame - this.space.scroll) * this.space.zoom;
	frameAt = (clientX: number) => this.space.scroll + (clientX - this.left) / this.space.zoom;
	private snapping = (e: { ctrlKey: boolean }) => this.space.snap !== e.ctrlKey;

	/** The frames in view. */
	view = $derived({ from: this.space.scroll, to: this.space.scroll + this.width / Math.max(this.space.zoom, 1e-6) });

	/** Each row's strips in view, as they're drawn. */
	rows = $derived.by(() => {
		const info = this.sq.info;
		const out = new Map<string, Drawn[]>();
		if (!info) return out;
		const d = this.drag;
		let shuffles = false;
		if (d?.kind === 'move' && d.started) shuffles = collides(info.strips, moved(info.strips, d.ids, d.frames, d.channels));
		const trims = d?.kind === 'trim' ? withLinked(info.strips, [d.strip.id]) : null;
		if (d?.kind === 'trim' && trims) {
			const at = info.strips.filter((s) => trims.has(s.id)).map((s) => {
				const t = trimmed(s, d.side, d.frames);
				return { id: s.id, picture: isPicture(s), channel: s.channel, start: t.start, end: t.start + t.length };
			});
			shuffles = collides(info.strips, at);
		}
		const { from, to } = this.view;
		for (const s of info.strips) {
			let drawn: Drawn = { strip: s, channel: s.channel, start: s.start, length: s.length, offset: s.offset, moving: false, shuffles: false };
			if (d?.kind === 'move' && d.started && d.ids.has(s.id)) drawn = { ...drawn, channel: s.channel + d.channels, start: s.start + d.frames, moving: true, shuffles };
			else if (d?.kind === 'trim' && trims?.has(s.id)) {
				const t = trimmed(s, d.side, d.frames);
				drawn = { ...drawn, start: t.start, length: t.length, offset: t.offset, moving: true, shuffles };
			}
			if (drawn.start + drawn.length < from || drawn.start > to) continue;
			const key = rowKey(isPicture(s), drawn.channel);
			const row = out.get(key);
			if (row) row.push(drawn);
			else out.set(key, [drawn]);
		}
		return out;
	});

	// ── Pressing ─────────────────────────────────────────────────────────────

	/** A press on a strip's body or handle: the Blade cuts it there. */
	pressStrip(e: PointerEvent, s: Strip, part: 'body' | 'start' | 'end'): void {
		if (e.button !== 0 || this.drag?.kind === 'move') return;
		e.stopPropagation();
		this.measure();
		if (this.space.tool === 'blade') return void splitStrips(this.sq, [s.id], this.cutAt(e));
		const picked = this.sq.picked.has(s.id);
		if (e.shiftKey) this.sq.toggle(s.id);
		else if (e.altKey) this.sq.select([s.id], { alone: true });
		else if (!picked) this.sq.select([s.id]);
		else this.space.active = s.id;
		(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
		if (part !== 'body') this.drag = { kind: 'trim', strip: s, side: part, x0: e.clientX, frames: 0 };
		else if (this.sq.picked.has(s.id)) this.startMove(e.clientX, rowUnder(e), false, s.id, picked && !e.shiftKey && !e.altKey);
	}

	/** A press on a cross-dissolve's upper half: it alone is chosen. */
	pressTransition(e: PointerEvent, id: string): void {
		if (e.button !== 0 || this.drag?.kind === 'move') return;
		e.stopPropagation();
		this.sq.chooseTransition(id);
	}

	/** A press on a lane's empty space: a box, or a click that selects nothing. */
	pressLane(e: PointerEvent): void {
		if (this.drag?.kind === 'move' && this.drag.grab) return;
		this.measure();
		if (e.button === 1 && e.ctrlKey) {
			e.preventDefault();
			const { zoom, channel } = this.space;
			this.drag = { kind: 'zoom', x0: e.clientX, y0: e.clientY, at: this.frameAt(e.clientX), zoom, channel };
		} else if (e.button === 1) {
			e.preventDefault();
			this.drag = { kind: 'pan', x0: e.clientX, scroll: this.space.scroll };
		} else if (e.button === 0) {
			this.drag = { kind: 'box', x0: e.clientX, y0: e.clientY, x1: e.clientX, y1: e.clientY, extend: e.shiftKey, started: false };
		} else return;
		(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
	}

	/** A press in the ruler: the playhead goes there and follows the drag. */
	pressRuler(e: PointerEvent): void {
		if (e.button !== 0) return;
		this.measure();
		this.player.pause();
		this.player.toFrame(this.scrubbed(e));
		this.drag = { kind: 'scrub' };
		(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
	}

	/** G: move the selection with the pointer until a click, Enter, or Esc or a right-click to
	    put it back. */
	grab(): void {
		const ids = this.sq.chosen();
		if (!ids.length || !this.sq.info) return;
		this.measure();
		this.startMove(this.pointer.x, rowAt(this.pointer.x, this.pointer.y), true, null, false);
	}

	private startMove(x0: number, c0: Row | null, grab: boolean, strip: string | null, narrow: boolean): void {
		const ids = withLinked(this.sq.info?.strips ?? [], this.sq.chosen());
		this.drag = { kind: 'move', ids, x0, c0, frames: 0, channels: 0, grab, started: grab, strip, narrow };
	}

	private measure(): void {
		const lane = this.root?.querySelector('.tl-ruler');
		if (lane) this.left = lane.getBoundingClientRect().left;
	}

	// ── Dragging ─────────────────────────────────────────────────────────────

	/** The frame the Blade cuts at: under the pointer, snapped while Snapping is on. */
	private cutAt(e: PointerEvent): number {
		const at = Math.round(this.frameAt(e.clientX));
		const info = this.sq.info;
		if (!info || !this.snapping(e)) return at;
		return at + snapped(0, [at], this.targets(info, new Set()), SNAP_PX / this.space.zoom);
	}

	moveTo(e: PointerEvent): void {
		this.pointer = { x: e.clientX, y: e.clientY };
		const d = this.drag;
		const info = this.sq.info;
		const over = this.space.tool === 'blade' && !d && e.target instanceof Element && !!e.target.closest('.st-lane') && !!this.root?.contains(e.target);
		if (over) this.measure();
		this.blade = over ? this.cutAt(e) : null;
		if (!d || !info) return;
		if (d.kind === 'scrub') this.player.toFrame(this.scrubbed(e));
		else if (d.kind === 'pan') this.space.scroll = d.scroll - (e.clientX - d.x0) / this.space.zoom;
		else if (d.kind === 'zoom') {
			// To the right and up is closer, the frame pressed staying put.
			this.space.zoom = clamp(d.zoom * 2 ** ((e.clientX - d.x0) / ZOOM_PX), MIN_ZOOM, MAX_ZOOM);
			this.space.scroll = d.at - (d.x0 - this.left) / this.space.zoom;
			this.space.channel = clamp(d.channel * 2 ** ((d.y0 - e.clientY) / ZOOM_PX), MIN_CHANNEL, MAX_CHANNEL);
		}
		else if (d.kind === 'box') {
			d.x1 = e.clientX;
			d.y1 = e.clientY;
			d.started ||= Math.hypot(d.x1 - d.x0, d.y1 - d.y0) > DRAG_PX;
		} else if (d.kind === 'trim') {
			const by = Math.round((e.clientX - d.x0) / this.space.zoom);
			const edge = d.side === 'end' ? d.strip.end : d.strip.start;
			const targets = this.targets(info, withLinked(info.strips, [d.strip.id]));
			d.frames = this.snapping(e) ? snapped(by, [edge], targets, SNAP_PX / this.space.zoom) : by;
		} else {
			const row = rowUnder(e);
			if (!d.started && Math.abs(e.clientX - d.x0) < DRAG_PX && row?.channel === d.c0?.channel) return;
			d.started = true;
			const by = Math.round((e.clientX - d.x0) / this.space.zoom);
			const mine = info.strips.filter((s) => d.ids.has(s.id));
			const edges = mine.flatMap((s) => [s.start, s.end]);
			d.frames = this.snapping(e) ? snapped(by, edges, this.targets(info, d.ids), SNAP_PX / this.space.zoom) : by;
			// Not before frame 0.
			d.frames = Math.max(d.frames, -Math.min(...mine.map((s) => s.start)));
			// Up and down within the section the move started in.
			if (row && d.c0 && row.picture === d.c0.picture) d.channels = row.channel - d.c0.channel;
			else if (row && !d.c0) d.c0 = row;
		}
	}

	/** The pointer let go, or a click ending G. */
	release(e: PointerEvent | KeyboardEvent): void {
		const d = this.drag;
		this.drag = null;
		const info = this.sq.info;
		if (!d || !info) return;
		if (d.kind === 'box') {
			if (!d.started) return void (d.extend || this.sq.selectNone());
			this.sq.select(inBox(this.root, d), { extend: d.extend });
		} else if (d.kind === 'trim') {
			if (!d.frames) return;
			const to = trimmed(d.strip, d.side, d.frames);
			void changeStrips(this.sq, t('Trim'), [d.strip.id], d.side === 'end' ? { length: to.length } : to);
		} else if (d.kind === 'move') {
			if (!d.started) {
				// A click on a strip of several selected selects it alone.
				if (d.narrow && d.strip) this.sq.select([d.strip]);
				return;
			}
			if (!d.frames && !d.channels) return;
			// The engine shuffles a move that overlaps up to the channels above, as Blender's G.
			void moveStrips(this.sq, [...d.ids], d.frames, d.channels);
		}
	}

	/** Esc or a right-click: the drag put back. */
	cancel(): boolean {
		if (!this.drag) return false;
		this.drag = null;
		return true;
	}

	// ── The view ─────────────────────────────────────────────────────────────

	/** The wheel zooms about the pointer, Ctrl+wheel or a sideways wheel pans, Shift+wheel
	    scrolls the channels under the pointer. */
	wheel(e: WheelEvent): void {
		this.measure();
		const section = (e.target as HTMLElement).closest('.st-section');
		if (e.shiftKey) {
			section?.scrollBy({ top: e.deltaY || e.deltaX });
		} else if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) {
			this.space.scroll += (e.deltaX || e.deltaY) / this.space.zoom / 2;
		} else {
			const at = this.frameAt(e.clientX);
			this.space.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, this.space.zoom * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
			this.space.scroll = at - (e.clientX - this.left) / this.space.zoom;
		}
		e.preventDefault();
	}

	/** Frames from `from` to `to` fitted to the lanes, a little room either side. */
	show(from: number, to: number): void {
		if (!this.width) return;
		const length = Math.max(to - from, 10);
		this.space.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, (this.width * 0.9) / length));
		this.space.scroll = from - (this.width * 0.05) / this.space.zoom;
	}

	/** Home: the whole sequence, and the channels used as tall as fits them, V1 and A1 by the
	    divider. */
	frameAll(): void {
		const info = this.sq.info;
		if (!info) return;
		this.show(Math.min(info.start, ...info.strips.map((s) => s.start)), Math.max(info.end, 1));
		const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
		const fits: number[] = [];
		for (const [section, used] of [['video', info.video_channels], ['audio', info.audio_channels]] as const) {
			const el = this.root?.querySelector<HTMLElement>(`.st-section.is-${section}`);
			if (!el) continue;
			el.scrollTop = 0;
			if (used && el.clientHeight) fits.push(el.clientHeight / used / rem);
		}
		if (fits.length) this.space.channel = clamp(Math.min(...fits), MIN_CHANNEL, MAX_CHANNEL);
	}

	/** Numpad .: the strips selected. */
	frameSelected(): void {
		const mine = (this.sq.info?.strips ?? []).filter((s) => this.sq.picked.has(s.id));
		if (mine.length) this.show(Math.min(...mine.map((s) => s.start)), Math.max(...mine.map((s) => s.end)));
	}

	zoomBy(step: number): void {
		const mid = this.space.scroll + this.width / 2 / this.space.zoom;
		this.space.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, this.space.zoom * step));
		this.space.scroll = mid - this.width / 2 / this.space.zoom;
	}
}

/** The channel's row under a point. */
function rowAt(x: number, y: number): Row | null {
	const row = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-channel]');
	return row ? { picture: row.dataset.section === 'video', channel: Number(row.dataset.channel) } : null;
}

const rowUnder = (e: PointerEvent) => rowAt(e.clientX, e.clientY);

/** The strips drawn inside a box. */
function inBox(root: HTMLElement | undefined, d: { x0: number; y0: number; x1: number; y1: number }): string[] {
	if (!root) return [];
	const [l, r] = [Math.min(d.x0, d.x1), Math.max(d.x0, d.x1)];
	const [top, bottom] = [Math.min(d.y0, d.y1), Math.max(d.y0, d.y1)];
	return [...root.querySelectorAll<HTMLElement>('.st-strip')].filter((el) => {
		const b = el.getBoundingClientRect();
		return b.right > l && b.left < r && b.bottom > top && b.top < bottom;
	}).map((el) => el.dataset.id!);
}

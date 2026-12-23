/* An image's annotation layers in the Image Viewer (docs/editors/annotations.md#on-an-image),
   Blender's annotation layers: each named, with its colour, thickness and opacity, shown or
   hidden, and its strokes, in the image's pixels, X from the left and Y from the bottom. The
   engine keeps them per image (`GET` and `PUT /api/annotations`, Read and Write Annotations'
   operation), a file's by its path and a reference's by its id, never in its pixels. Each change
   is written whole and is an undo step, a drag of a slider one once it settles; a stroke goes on
   the active layer, made as Blender makes its first, Note, when there's none, and the eraser
   cuts every shown layer, as Blender's does. A change from elsewhere (a run, another window) is
   read again once this one has none of its own on the way. */

import { engineCall } from '#lib/app/engine.svelte.ts';
import type { DataChange } from '#lib/app/data-change.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { Annotating } from '#lib/app/annotate/annotating.svelte.ts';
import { PEN_THICKNESS, type Point, type Stroke } from '#lib/app/annotate/strokes.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** A stroke, and the layer it's on while the eraser has every shown layer's. */
export interface LayerStroke extends Stroke {
	layer?: string;
}

export interface Layer {
	name: string;
	/** `#RRGGBB`. */
	colour: string;
	/** In the image's pixels, 1 to 10. */
	thickness: number;
	/** 0 to 1, the layer faded as a whole. */
	opacity: number;
	hidden: boolean;
	strokes: LayerStroke[];
}

/** A layer as the engine keeps it: each stroke its points. */
type Kept = Omit<Layer, 'strokes'> & { strokes: number[][] };

/** Blender's first layer's name, and the engine's defaults (`annotations.py`). */
export const LAYER_NAME = 'Note';
export const LAYER_COLOUR = '#00D3F3';

/** Where the image is on screen, from the canvas: the Annotate tool's surface. */
export interface AnnotatedView {
	at: (e: { clientX: number; clientY: number }) => Point;
	scale: () => number;
	capture: (e: PointerEvent) => void;
}

let made = 0;
const strokeId = () => `is${++made}`;

const fromKept = (kept: Kept[]): Layer[] => kept.map((l) => ({ ...l, strokes: l.strokes.map((points) => ({ id: strokeId(), points })) }));
const toKept = (layers: Layer[]): Kept[] => layers.map(({ strokes, ...l }) => ({ ...l, strokes: strokes.map((s) => s.points) }));

/** `name`, or Blender's next free `name.001` if it's taken, as the engine makes it. */
export function uniqueName(name: string, taken: string[]): string {
	if (!taken.includes(name)) return name;
	const base = /^(.*)\.\d{3}$/.exec(name)?.[1] ?? name;
	let n = 1;
	while (taken.includes(`${base}.${String(n).padStart(3, '0')}`)) n++;
	return `${base}.${String(n).padStart(3, '0')}`;
}

export const newLayer = (name: string): Layer => ({ name, colour: LAYER_COLOUR, thickness: PEN_THICKNESS, opacity: 1, hidden: false, strokes: [] });

const SETTLE_MS = 500;

export class ImageAnnotations {
	/** The image's layers, bottom first; replaced whole, never changed in place. */
	layers = $state.raw<Layer[]>([]);
	/** The image whose layers they are: a file's whole path or a reference. */
	key = $state<string | null>(null);
	view: AnnotatedView | null = null;
	readonly annotating: Annotating;

	#active: { get: () => string; set: (name: string) => void };
	/** What the engine was last given or gave, as JSON, so a change heard that's this one's own
	    changes nothing. */
	#written = '';
	#pending = 0;
	#writes: Promise<unknown> = Promise.resolve();
	#settling: { name: string; before: Layer[]; timer: ReturnType<typeof setTimeout> } | null = null;
	/** The layers before the stroke being drawn or erased. */
	#before: Layer[] = [];

	constructor(active: { get: () => string; set: (name: string) => void }) {
		this.#active = active;
		this.annotating = new Annotating({
			at: (e) => this.view?.at(e) ?? { x: 0, y: 0 },
			scale: () => this.view?.scale() ?? 1,
			pen: () => ({ colour: this.active?.colour ?? LAYER_COLOUR, thickness: this.active?.thickness ?? PEN_THICKNESS }),
			strokes: () => this.layers.filter((l) => !l.hidden).flatMap((l) => l.strokes.map((s) => ({ ...s, layer: l.name }))),
			set: (strokes) => this.#put(strokes),
			snapshot: () => {
				this.#before = this.layers;
				return [];
			},
			step: (name, _before, deletes) => this.#commit(name, this.#before, deletes),
			newId: strokeId,
			capture: (e) => this.view?.capture(e)
		});
	}

	/** The layer strokes go on: the one picked, or the top one. */
	get active(): Layer | null {
		const name = this.#active.get();
		return this.layers.find((l) => l.name === name) ?? this.layers.at(-1) ?? null;
	}

	pick(name: string): void {
		this.#active.set(name);
	}

	/** Show an image's layers, read from the engine. */
	show(key: string | null): void {
		if (key === this.key) return;
		this.#settle();
		this.annotating.stop();
		this.key = key;
		this.layers = [];
		this.#written = '';
		if (key) void this.#read(key);
	}

	async #read(key: string): Promise<void> {
		const got = await engineCall<{ layers: Kept[] }>('GET', `/api/annotations?image=${encodeURIComponent(key)}`, undefined, { quiet: true });
		if (!got || key !== this.key) return;
		const text = JSON.stringify(got.layers);
		if (text === this.#written) return;
		this.#written = text;
		this.layers = fromKept(got.layers);
	}

	/** A change the engine announced: another's to this image is read again, once this one's own
	    have landed and nothing is being drawn. */
	heard(c: DataChange): void {
		if (!this.key || (c.what !== '*' && (c.what !== 'annotations' || c.key !== this.key))) return;
		if (this.#pending || this.#settling || this.annotating.shown || this.annotating.eraser) return;
		void this.#read(this.key);
	}

	// ── Changes, each an undo step ───────────────────────────────────────────

	/** The strokes as the tool left them: each back on its layer, a new one on the active layer
	    (Note, made, when there's none). A hidden layer keeps what it had. */
	#put(strokes: LayerStroke[]): void {
		let layers = this.layers;
		let target = this.active?.name;
		if (!target) {
			layers = [newLayer(LAYER_NAME)];
			target = LAYER_NAME;
			this.#active.set(target);
		}
		const by = new Map<string, LayerStroke[]>();
		for (const s of strokes) {
			const name = s.layer ?? target;
			const { layer: _, colour: __, thickness: ___, ...kept } = s;
			by.set(name, [...(by.get(name) ?? []), kept]);
		}
		this.layers = layers.map((l) => ({ ...l, strokes: l.hidden ? [...l.strokes, ...(by.get(l.name) ?? [])] : (by.get(l.name) ?? []) }));
	}

	#commit(name: string, before: Layer[], deletes = false): void {
		const key = this.key;
		const after = this.layers;
		if (!key || after === before) return;
		this.#write(key, after);
		history.push({ name, undo: () => this.#restore(key, before), redo: () => this.#restore(key, after), deletes });
	}

	#restore(key: string, layers: Layer[]): void {
		if (key === this.key) {
			this.#settle();
			this.layers = layers;
		}
		this.#write(key, layers);
	}

	/** Each write sent once the one before has landed, so the engine keeps the last made (a
	    stroke and its undo at once could otherwise land the other way round). */
	#write(key: string, layers: Layer[]): void {
		const kept = toKept(layers);
		if (key === this.key) this.#written = JSON.stringify(kept);
		this.#pending++;
		this.#writes = this.#writes
			.then(() => engineCall('PUT', '/api/annotations', { image: key, layers: kept }))
			.catch(() => {})
			.finally(() => this.#pending--);
	}

	/** Change the layers, one step named `name`; with `settle`, one step once the changes stop,
	    as a slider's drag is;
	    `deletes` is for a change that deleted strokes (its sound). */
	change(name: string, next: (layers: Layer[]) => Layer[], settle = false, deletes = false): void {
		if (!this.key) return;
		const was = this.layers;
		if (!settle) {
			this.#settle();
			this.layers = next(this.layers);
			this.#commit(name, was, deletes);
			return;
		}
		const before = this.#settling?.before ?? was;
		if (this.#settling) clearTimeout(this.#settling.timer);
		this.layers = next(this.layers);
		this.#settling = { name, before, timer: setTimeout(() => this.#settle(), SETTLE_MS) };
	}

	/** A slider's changes made their step now. */
	#settle(): void {
		const s = this.#settling;
		if (!s) return;
		clearTimeout(s.timer);
		this.#settling = null;
		this.#commit(s.name, s.before);
	}

	/** Change one layer's settings. */
	setLayer(layer: string, patch: Partial<Omit<Layer, 'strokes'>>, name: string, settle = false): void {
		if (patch.name !== undefined) {
			const taken = this.layers.filter((l) => l.name !== layer).map((l) => l.name);
			const named = uniqueName(patch.name.trim() || LAYER_NAME, taken);
			patch = { ...patch, name: named };
			if (this.active?.name === layer) this.#active.set(named);
		}
		this.change(name, (ls) => ls.map((l) => (l.name === layer ? { ...l, ...patch } : l)), settle);
	}

	/** Blender's + : a new layer on top, the active one. */
	addLayer(): void {
		const name = uniqueName(LAYER_NAME, this.layers.map((l) => l.name));
		this.change(t('Add Annotation Layer'), (ls) => [...ls, newLayer(name)]);
		this.#active.set(name);
	}

	/** Blender's − : the active layer, and its strokes. */
	removeLayer(): void {
		const gone = this.active;
		if (!gone) return;
		const at = this.layers.indexOf(gone);
		this.change(t('Remove Annotation Layer'), (ls) => ls.filter((l) => l !== gone));
		const next = this.layers[Math.min(at, this.layers.length - 1)];
		if (next) this.#active.set(next.name);
	}

	/** The active layer one up (toward the top, drawn later) or down. */
	moveLayer(by: 1 | -1): void {
		const layer = this.active;
		if (!layer) return;
		const at = this.layers.indexOf(layer);
		const to = at + by;
		if (to < 0 || to >= this.layers.length) return;
		this.change(t('Move Annotation Layer'), (ls) => {
			const out = [...ls];
			[out[at], out[to]] = [out[to], out[at]];
			return out;
		});
	}

	/** Every layer, one step, as Delete Annotations is elsewhere. */
	clear(): void {
		if (this.layers.length) this.change(t('Delete Annotations'), () => [], false, true);
	}
}

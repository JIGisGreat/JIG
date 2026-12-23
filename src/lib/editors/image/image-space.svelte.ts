/* What an Image Viewer shows (docs/editors/image-viewer.md): the area's state (a file, or an
   image's reference and where it came from; Follow Previews; the view; Display Channels), the
   images opened this session, the latest runs' image results from the log, a file read into
   the engine's images as Load Image reads one, and opening an image in an Image Viewer as
   Preferences › Open Editors says. */

import { engine, engineCall } from '#lib/app/engine.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { opensContent } from '#lib/app/editor-sockets.ts';
import { space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { isImage, lastPreview } from '#lib/graph/images.svelte.ts';
import { imageResources } from '../assets/images.svelte.ts';
import { IMAGE_EXTENSIONS } from '../files/file-dialog.svelte.ts';
import { baseName } from '../files/files.svelte.ts';
import type { Channel } from '#lib/colour/gl-picture.ts';
import { VIEW_DEFAULTS, type View } from '#lib/colour/view-transform.ts';

/** Blender's Display Channels, as the canvas draws them. */
export type Channels = Channel;

/** Where a reference came from, for its name and the sidebar. */
export interface ImageFrom {
	/** What it's called: a resource's name, a result's output, a file's name. */
	name: string;
	/** A run's workflow, and the output or Preview that gave it. */
	workflow?: string;
	output?: string;
	node?: string;
	resource?: boolean;
}

export interface ImageSpace extends Record<string, unknown> {
	/** A file shown, the engine's full path; its picture is read in as `ref`. */
	path: string | null;
	/** An EXR file's layer shown, one of its `layers`; empty for its unnamed channels or first. */
	layer: string;
	/** The image shown, `image:<id>`: a file's as read, a resource, a run's result. */
	ref: string | null;
	from: ImageFrom | null;
	/** Shows the image a Preview showed last instead (`lastPreview`). */
	follow: boolean;
	/** The view: null zoom is Home's, worked out for the area's size. */
	zoom: number | null;
	x: number;
	y: number;
	channels: Channels;
	/** The view transform it's shown through (docs/editors/image-viewer.md#colour-management). */
	view: View;
	exposure: number;
	gamma: number;
	/** The annotation layer strokes go on, by name (docs/editors/annotations.md#on-an-image). */
	annotation: string;
	toolbar: boolean;
	sidebar: boolean;
	tab: string;
}

export function imageSpace(area: AreaLeaf): ImageSpace {
	return areaSpace<ImageSpace>(area, 'image', () => ({
		path: null, layer: '', ref: null, from: null, follow: false, zoom: null, x: 0, y: 0, channels: 'colour_alpha', ...VIEW_DEFAULTS,
		annotation: '', toolbar: true, sidebar: false, tab: 'image'
	}));
}

/** What the area shows now: a Preview's image while it follows them. */
export function shownIn(s: ImageSpace): { ref: string | null; path: string | null; from: ImageFrom | null } {
	if (s.follow) {
		const p = lastPreview;
		return { ref: p.ref, path: null, from: p.ref ? { name: p.workflow, workflow: p.workflow, node: p.node } : null };
	}
	return { ref: s.ref, path: s.path, from: s.from };
}

/** Whether a file is a picture the engine reads, by its extension. */
export const isPicturePath = (path: string): boolean => IMAGE_EXTENSIONS.some((x) => path.toLowerCase().endsWith(x));

// ── Opened this session ──────────────────────────────────────────────────────

export interface Opened {
	path: string | null;
	ref: string | null;
	from: ImageFrom | null;
}

/** The images opened this session, newest first: the header's browser. */
export const opened = $state<{ list: Opened[] }>({ list: [] });

const same = (a: Opened, b: Opened) => (a.path ? a.path === b.path : !b.path && a.ref === b.ref);

export function remember(o: Opened): void {
	if (!o.path && !o.ref) return;
	opened.list = [o, ...opened.list.filter((x) => !same(x, o))].slice(0, 20);
}

function reset(s: ImageSpace): void {
	s.follow = false;
	s.zoom = null;
}

/** Show a file in an area, Home's view. */
export function showFile(area: AreaLeaf, path: string): void {
	fileIn(imageSpace(area), path);
}

function fileIn(s: ImageSpace, path: string): void {
	if (s.path !== path || s.follow) {
		reset(s);
		s.path = path;
		s.layer = '';
		s.ref = null;
		s.from = { name: baseName(path) };
	}
	remember({ path, ref: null, from: s.from });
}

/** Where a reference came from when nothing says: a resource's name, or nothing. */
function named(ref: string): ImageFrom | null {
	const kept = imageResources.list.find((r) => r.key === ref);
	return kept ? { name: kept.name, resource: true } : null;
}

/** Show an image's reference in an area: a resource, a run's result. */
export function showRef(area: AreaLeaf, ref: string, from: ImageFrom | null): void {
	refIn(imageSpace(area), ref, from);
}

function refIn(s: ImageSpace, ref: string, from: ImageFrom | null): void {
	from ??= named(ref);
	if (s.path || s.ref !== ref || s.follow) {
		reset(s);
		s.path = null;
		s.ref = ref;
	}
	s.from = from;
	remember({ path: null, ref, from });
}

export function showOpened(area: AreaLeaf, o: Opened): void {
	if (o.path) showFile(area, o.path);
	else if (o.ref) showRef(area, o.ref, o.from);
}

/** A file's path or a reference shown in an area's state, as Open shows it. */
function valueIn(s: ImageSpace, value: string): void {
	if (isImage(value)) refIn(s, value, null);
	else fileIn(s, value);
}

// What a dashboard's wire gives an Image Viewer
// (docs/editors/dashboard/placements.md#area-widgets).
opensContent('image', 'image', (s, v) => valueIn(s as ImageSpace, String(v)));

/** Open an image in an Image Viewer of this workspace, or one opened as Preferences says
    (docs/editors/window/editor-types.md#opening-editors): a file's path or a reference. */
export async function openImage(value: string, from: ImageFrom | null = null): Promise<void> {
	const target = await editorArea('image');
	if (!target) return;
	if (isImage(value)) showRef(target, value, from);
	else showFile(target, value);
}

// ── What an image is ─────────────────────────────────────────────────────────

/** Image Info's answer: the sidebar's. */
export interface ImageInfo {
	width: number;
	height: number;
	format: string;
	size: number;
	has_transparency: boolean;
	/** RGBA, RGB, Y (grey), YA, or an EXR layer's own (XYZ). */
	channels: string;
	/** 8, 16 or 32 bits a channel, or half or float. */
	depth: string;
	/** A file's layers, an EXR's (a file read in lists its unnamed one's as empty); a reference
		is one, so has none. */
	layers: string[];
	/** The layer a file read in kept. */
	layer?: string;
}

/** Whether an image's values are floating point, so Sample reads them from the engine. */
export const isFloat = (info: ImageInfo | null): boolean => info?.depth === 'half' || info?.depth === 'float';

/** A file read into the engine's images, as Load Image reads one (an EXR's `layer`): its
    reference and what it is, with the file's layers, or null, said, when it can't be. */
export const loadFile = (path: string, layer = '') => engineCall<{ ref: string } & ImageInfo>('POST', '/api/images/load', { path, layer });

/** An EXR reference's values, RGBA half floats from the top row, linear and premultiplied: what
    the canvas draws and Sample reads. */
export async function loadPixels(ref: string): Promise<{ width: number; height: number; values: Uint16Array } | null> {
	try {
		const res = await fetch(`/api/images/${ref.slice('image:'.length)}/pixels`);
		if (!res.ok) return null;
		const values = new Uint16Array(await res.arrayBuffer());
		return { width: Number(res.headers.get('x-width')), height: Number(res.headers.get('x-height')), values };
	} catch {
		return null;
	}
}

/** What a reference's image is. */
export const describe = (ref: string) =>
	engineCall<ImageInfo>('GET', `/api/images/${ref.slice('image:'.length)}/info`, undefined, { quiet: true });

// ── Run results ──────────────────────────────────────────────────────────────

export interface Result {
	ref: string;
	from: ImageFrom;
}

/** The images in the latest runs' results in the log, newest first, `max` of them. */
export function runResults(max = 12): Result[] {
	const found: Result[] = [];
	const log = engine.log;
	for (let i = log.length - 1; i >= 0 && found.length < max; i--) {
		const e = log[i];
		if (e.level !== 'result' || !e.outputs) continue;
		const workflow = e.workflow?.name ?? '';
		for (const o of e.outputs) {
			const refs = isImage(o.value) ? [o.value] : Array.isArray(o.value) ? o.value.filter(isImage) : [];
			for (const ref of refs) {
				if (found.length < max && !found.some((f) => f.ref === ref)) found.push({ ref, from: { name: o.name, workflow, output: o.name } });
			}
		}
	}
	return found;
}

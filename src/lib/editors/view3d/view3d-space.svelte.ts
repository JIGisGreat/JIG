/* What a 3D Viewer shows (docs/editors/3d-viewer.md): the area's state (a 3D file, or a geometry
   and where it came from; Follow Previews; the view, shading, overlays and view transform; the
   parts selected), the geometry opened this session, the latest runs' geometry results from the
   log, what one is (Geometry Info), and opening one in a 3D Viewer as Preferences › Open Editors
   says. */

import { engine, engineCall } from '#lib/app/engine.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { opensContent } from '#lib/app/editor-sockets.ts';
import { space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { lastViewablePreview } from '#lib/graph/geometry.svelte.ts';
import { isViewable, viewRef, type Viewable } from '#lib/graph/preview-summary.ts';
import { VIEW_DEFAULTS, type View } from '#lib/colour/view-transform.ts';
import { CLIP, LENS, type Pose } from './view3d-view.ts';

/** The 3D files a 3D Viewer opens, by extension: what Load Geometry reads. */
export const GEOMETRY_EXTENSIONS = ['.gltf', '.glb', '.obj', '.usd', '.usda', '.usdc', '.usdz'];

export const isGeometryPath = (path: string): boolean => GEOMETRY_EXTENSIONS.some((x) => path.toLowerCase().endsWith(x));

/** Where a geometry or material shown came from, for its name and the sidebar. */
export interface ViewableFrom {
	name: string;
	workflow?: string;
	output?: string;
	node?: string;
}

/** Blender's viewport shading: Wireframe, Solid and Material Preview. */
export type Shading = 'wireframe' | 'solid' | 'material';

/** Solid shading's Colour, as Blender's: the material's, one for all, one for each part, the
    points' colour attribute, or the material's base colour texture. */
export type SolidColour = 'material' | 'single' | 'random' | 'attribute' | 'texture';

export interface View3DSpace extends Record<string, unknown> {
	/** A 3D file shown, the engine's full path. */
	path: string | null;
	/** A geometry shown instead: a run's result, its reference and counts, or a material on the
	    preview sphere. */
	geometry: Viewable | null;
	from: ViewableFrom | null;
	/** Shows the geometry or material a Preview showed last instead (`lastViewablePreview`). */
	follow: boolean;
	/** Where it's looked at from, or null for Frame All once it's drawn. */
	pose: Pose | null;
	ortho: boolean;
	lens: number;
	clip_start: number;
	clip_end: number;
	shading: Shading;
	colour: SolidColour;
	/** Overlays: the floor's grid, its X and Y axes, and Statistics. */
	floor: boolean;
	axes: boolean;
	stats: boolean;
	/** The parts selected, by their place among the geometry's, the active one last. */
	selected: number[];
	/** The view transform (docs/editors/image-viewer.md#colour-management). */
	view: View;
	exposure: number;
	gamma: number;
	sidebar: boolean;
	tab: string;
}

export function view3dSpace(area: AreaLeaf): View3DSpace {
	return areaSpace<View3DSpace>(area, 'view3d', () => ({
		path: null, geometry: null, from: null, follow: false, pose: null, ortho: false, lens: LENS.default, clip_start: CLIP.start, clip_end: CLIP.end,
		shading: 'solid', colour: 'material', floor: true, axes: true, stats: false, selected: [],
		...VIEW_DEFAULTS, sidebar: false, tab: 'geometry'
	}));
}

export interface Shown {
	/** What the engine is asked to send: a file's path or a geometry's reference. */
	value: string | null;
	path: string | null;
	geometry: Viewable | null;
	from: ViewableFrom | null;
}

/** What the area shows now: a Preview's geometry while it follows them. */
export function shownIn(s: View3DSpace): Shown {
	if (s.follow) {
		const p = lastViewablePreview;
		const g = p.value;
		return { value: g ? viewRef(g) : null, path: null, geometry: g, from: g ? { name: p.workflow || p.node, workflow: p.workflow, node: p.node } : null };
	}
	return { value: s.path ?? (s.geometry ? viewRef(s.geometry) : null), path: s.path, geometry: s.path ? null : s.geometry, from: s.from };
}

// ── Opened this session ──────────────────────────────────────────────────────

export interface Opened {
	path: string | null;
	geometry: Viewable | null;
	from: ViewableFrom | null;
}

/** The geometry opened this session, newest first: the header's browser. */
export const opened = $state<{ list: Opened[] }>({ list: [] });

const keyOf = (o: { path: string | null; geometry: Viewable | null }) => o.path ?? (o.geometry ? viewRef(o.geometry) : '');

export function remember(o: Opened): void {
	if (!keyOf(o)) return;
	opened.list = [o, ...opened.list.filter((x) => keyOf(x) !== keyOf(o))].slice(0, 20);
}

/** Whether the area shows this, as it is, not by following a Preview. */
export const showing = (s: View3DSpace, o: { path: string | null; geometry: Viewable | null }): boolean => !s.follow && keyOf(s) === keyOf(o);

/** Show a file, a geometry or a material in an area, framed once it's drawn, nothing selected. */
export function showViewable(area: AreaLeaf, o: Opened): void {
	viewableIn(view3dSpace(area), o);
}

function viewableIn(s: View3DSpace, o: Opened): void {
	if (!showing(s, o)) {
		s.follow = false;
		s.pose = null;
		s.selected = [];
		s.path = o.path;
		s.geometry = o.path ? null : o.geometry;
	}
	s.from = o.from;
	remember(o);
}

/** A geometry's or material's name: its file's, or its workflow's and output's. */
export const viewableName = (o: { path: string | null; from: ViewableFrom | null }): string => o.from?.name || (o.path ? o.path.split(/[\\/]/).pop() || o.path : '');

/** A 3D file's path, a geometry or a material as Open shows it. */
function opening(value: string | Viewable, from: ViewableFrom | null): Opened {
	const path = typeof value === 'string' ? value : null;
	const o = { path, geometry: path ? null : (value as Viewable), from: null };
	return { ...o, from: from ?? (path ? { name: viewableName(o) } : null) };
}

// What a dashboard's wire gives a 3D Viewer (docs/editors/dashboard/placements.md#area-widgets).
opensContent('view3d', 'geometry', (s, v) => viewableIn(s as View3DSpace, opening(v as string | Viewable, null)));

/** Open a 3D file's path, a geometry or a material in a 3D Viewer of this workspace, or one opened as
    Preferences says (docs/editors/window/editor-types.md#opening-editors). */
export async function openViewable(value: string | Viewable, from: ViewableFrom | null = null): Promise<void> {
	const target = await editorArea('view3d');
	if (!target) return;
	showViewable(target, opening(value, from));
}

// ── What it is ───────────────────────────────────────────────────────────────

/** Geometry Info's answer: the sidebar's Geometry tab and Statistics. */
export interface GeometryInfo {
	points: number;
	edges: number;
	faces: number;
	corners: number;
	instances: number;
	min: [number, number, number];
	max: [number, number, number];
	attributes: { name: string; domain: string; type: string }[];
	parts: string[];
}

export const describe = (value: string) =>
	engineCall<GeometryInfo>('GET', `/api/geometry/info?value=${encodeURIComponent(value)}`, undefined, { quiet: true });

/** Where the browser loads a geometry as binary glTF. */
/** A geometry's binary glTF; with `materialx`, its materials' MaterialX documents too, which
    Material Preview draws. */
export const glbUrl = (value: string, materialx = false): string =>
	`/api/geometry?value=${encodeURIComponent(value)}${materialx ? '&materialx=true' : ''}`;

// ── Run results ──────────────────────────────────────────────────────────────

export interface Result {
	geometry: Viewable;
	from: ViewableFrom;
}

/** The geometry in the latest runs' results in the log, newest first, `max` of them. */
export function runResults(max = 12): Result[] {
	const found: Result[] = [];
	const seen = new Set<string>();
	const log = engine.log;
	for (let i = log.length - 1; i >= 0 && found.length < max; i--) {
		const e = log[i];
		if (e.level !== 'result' || !e.outputs) continue;
		const workflow = e.workflow?.name ?? '';
		for (const o of e.outputs) {
			if (found.length >= max || !isViewable(o.value) || seen.has(viewRef(o.value))) continue;
			seen.add(viewRef(o.value));
			found.push({ geometry: o.value, from: { name: o.name, workflow, output: o.name } });
		}
	}
	return found;
}

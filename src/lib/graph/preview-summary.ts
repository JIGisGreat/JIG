/* A node's folded output preview in one line
   (docs/editors/node-editor/nodes-and-links.md#output-previews): what's there, without drawing it.
   */

import { isImage } from './images.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { amountsOf } from '#lib/utils/list.ts';
import { nodeDef } from './registry.svelte.ts';

/** A Geometry value: its reference and counts (docs/nodes/geometry/the-value.md). */
export interface GeometryValue {
	geometry: string;
	points: number;
	edges: number;
	faces: number;
	corners: number;
	instances: number;
}

export function isGeometry(value: unknown): value is GeometryValue {
	const g = value as GeometryValue | null;
	return !!g && typeof g === 'object' && typeof g.geometry === 'string' && g.geometry.startsWith('geometry:');
}

/** A Material value: its reference, its surface's node type, how many nodes make it and the
    images it names (docs/nodes/materials.md#the-material-value). */
export interface MaterialValue {
	material: string;
	surface: string;
	nodes: number;
	images: string[];
}

export function isMaterial(value: unknown): value is MaterialValue {
	const m = value as MaterialValue | null;
	return !!m && typeof m === 'object' && typeof m.material === 'string' && m.material.startsWith('material:');
}

/** What a 3D Viewer shows from a run: a geometry, or a material on the preview sphere. */
export type Viewable = GeometryValue | MaterialValue;

export const isViewable = (value: unknown): value is Viewable => isGeometry(value) || isMaterial(value);

/** The reference the engine is asked to draw. */
export const viewRef = (v: Viewable): string => ('material' in v ? v.material : v.geometry);

/** A material's surface and nodes in a line: OpenPBR Surface, 3 nodes. */
export function materialSummary(m: MaterialValue): string {
	const surface = nodeDef(m.surface)?.label;
	const nodes = t(['{n} node', '{n} nodes'], { n: m.nodes });
	return surface ? amountsOf([t.node(surface), nodes]) : nodes;
}

/** A geometry's counts in a line, as Blender's socket inspection gives them. */
export function geometryCounts(g: GeometryValue): string {
	const parts = [t(['{n} point', '{n} points'], { n: g.points }), t(['{n} face', '{n} faces'], { n: g.faces })];
	if (g.instances) parts.push(t(['{n} instance', '{n} instances'], { n: g.instances }));
	return amountsOf(parts);
}

/** A value in a few words: short text as it is, longer text by its length, lists and objects
    by their size, and images, geometry and charts (by its socket's `type`) as what they are. */
export function summarize(value: unknown, type?: string): string {
	if (value === null || value === undefined) return '—';
	if (type === 'chart') return t('Chart');
	if (isGeometry(value)) return geometryCounts(value);
	if (isMaterial(value)) return materialSummary(value);
	if (isImage(value)) return t('Image');
	if (Array.isArray(value) && value.length > 0 && value.every(isImage)) return t(['{n} image', '{n} images'], { n: value.length });
	if (typeof value === 'string') {
		if (!value) return t('Empty text');
		return value.length <= 60 && !value.includes('\n') ? value : t(['{n} character', '{n} characters'], { n: value.length });
	}
	if (typeof value === 'number') return String(Number(value.toFixed(6)));
	if (typeof value === 'boolean') return value ? t('True') : t('False');
	if (Array.isArray(value)) return t(['{n} item', '{n} items'], { n: value.length });
	if (typeof value === 'object') return t(['{n} field', '{n} fields'], { n: Object.keys(value).length });
	return String(value);
}

/** The last line of text being written, so a folded stream still shows it's going. */
export function lastLine(text: string): string {
	const end = text.trimEnd();
	return end.slice(end.lastIndexOf('\n') + 1);
}

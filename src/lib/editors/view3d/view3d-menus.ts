/* The 3D Viewer's menus (docs/editors/3d-viewer.md#menus-and-keys): Geometry, View and Select,
   the header's browser, shading and overlays, built from what the viewer gives them, so its
   component holds only state. */

import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { RECENT, viewerKinds } from '#lib/app/browser-entries.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { lastViewablePreview } from '#lib/graph/geometry.svelte.ts';
import { isMaterial, viewRef } from '#lib/graph/preview-summary.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
import type { Navigation } from './navigation.svelte.ts';
import { viewableName, opened, runResults, showing, type Opened, type Shading, type Shown, type SolidColour, type View3DSpace } from './view3d-space.svelte.ts';
import type { AxisView } from './view3d-view.ts';

/** What the menus act through. */
export interface Viewer {
	area: string;
	space: View3DSpace;
	shown: Shown;
	nav: Navigation;
	/** How many parts what's drawn has. */
	parts: number;
	open: () => void;
	close: () => void;
	frameAll: () => void;
	frameSelected: () => void;
	toggleOrtho: () => void;
	showOpened: (o: Opened) => void;
	follow: () => void;
	select: (parts: number[]) => void;
}

export function geometryMenu(v: Viewer): MenuButtonItem[] {
	const { path, value } = v.shown;
	return [
		{ id: 'open', label: t('Open…'), icon: 'lucide:folder-open', keys: t('Alt+O', null, 'key'), onclick: v.open },
		...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', separator: true, disabled: !path, onclick: () => path && void showInFileBrowser(path, false) }] : []),
		{ id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, disabled: !value, onclick: v.close }
	];
}

const views = (): { id: AxisView; label: string; keys: string }[] => [
	{ id: 'top', label: t('Top'), keys: t('Numpad 7', null, 'key') },
	{ id: 'bottom', label: t('Bottom'), keys: t('Ctrl+Numpad 7', null, 'key') },
	{ id: 'front', label: t('Front'), keys: t('Numpad 1', null, 'key') },
	{ id: 'back', label: t('Back'), keys: t('Ctrl+Numpad 1', null, 'key') },
	{ id: 'right', label: t('Right'), keys: t('Numpad 3', null, 'key') },
	{ id: 'left', label: t('Left'), keys: t('Ctrl+Numpad 3', null, 'key') }
];

export function viewMenu(v: Viewer): MenuButtonItem[] {
	const n = v.nav;
	const none = !v.shown.value;
	return [
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: v.space.sidebar, onclick: () => (v.space.sidebar = !v.space.sidebar) },
		{ id: 'follow', label: t('Follow Previews'), icon: 'lucide:eye', separator: true, checked: v.space.follow, description: tip('Show the geometry a Preview showed last, in any workflow, as it changes'), onclick: () => (v.space.follow ? (v.space.follow = false) : v.follow()) },
		{ id: 'all', label: t('Frame All'), separator: true, keys: t('Home', null, 'key'), disabled: none, onclick: v.frameAll },
		{ id: 'selected', label: t('Frame Selected'), keys: t('Numpad .', null, 'key'), disabled: none || !v.space.selected.length, onclick: v.frameSelected },
		{ id: 'viewpoint', label: t('Viewpoint'), separator: true, children: views().map((w) => ({ ...w, onclick: () => n.axis(w.id) })) },
		{
			id: 'navigation', label: t('Navigation'),
			children: [
				{ id: 'left', label: t('Orbit Left'), keys: t('Numpad 4', null, 'key'), onclick: () => n.step(-1, 0) },
				{ id: 'right', label: t('Orbit Right'), keys: t('Numpad 6', null, 'key'), onclick: () => n.step(1, 0) },
				{ id: 'up', label: t('Orbit Up'), keys: t('Numpad 8', null, 'key'), onclick: () => n.step(0, 1) },
				{ id: 'down', label: t('Orbit Down'), keys: t('Numpad 2', null, 'key'), onclick: () => n.step(0, -1) },
				{ id: 'opposite', label: t('Orbit Opposite'), keys: t('Numpad 9', null, 'key'), onclick: () => n.opposite() },
				{ id: 'in', label: t('Zoom In'), separator: true, keys: t('Numpad +', null, 'key'), onclick: () => n.zoomStep(1) },
				{ id: 'out', label: t('Zoom Out'), keys: t('Numpad -', null, 'key'), onclick: () => n.zoomStep(-1) }
			]
		},
		{ id: 'ortho', label: t('Perspective/Orthographic'), keys: t('Numpad 5', null, 'key'), checked: v.space.ortho, onclick: v.toggleOrtho },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(v.area) }
	];
}

export function selectMenu(v: Viewer): MenuButtonItem[] {
	const all = [...Array(v.parts).keys()];
	const picked = new Set(v.space.selected);
	return [
		{ id: 'all', label: t('All'), keys: t('A', null, 'key'), disabled: !v.parts, onclick: () => v.select(all) },
		{ id: 'none', label: t('None'), keys: t('Alt+A', null, 'key'), disabled: !picked.size, onclick: () => v.select([]) },
		{ id: 'invert', label: t('Invert'), keys: t('Ctrl+I', null, 'key'), disabled: !v.parts, onclick: () => v.select(all.filter((i) => !picked.has(i))) }
	];
}

export const shadingChoices = (): { value: Shading; label: string; icon: string }[] => [
	{ value: 'wireframe', label: t('Wireframe'), icon: 'lucide:globe' },
	{ value: 'solid', label: t('Solid'), icon: 'lucide:circle' },
	{ value: 'material', label: t('Material Preview'), icon: 'lucide:sparkles' }
];

const colourChoices = (): { value: SolidColour; label: string; description: string }[] => [
	{ value: 'material', label: t('Material'), description: tip('Each material’s base colour') },
	{ value: 'single', label: t('Single'), description: tip('One grey for everything') },
	{ value: 'random', label: t('Random'), description: tip('A colour of its own for each part') },
	{ value: 'attribute', label: t('Attribute'), description: tip('The points’ Colour attribute, where they have one') },
	{ value: 'texture', label: t('Texture'), description: tip('Each material’s base colour texture') }
];

/** Solid's Colour, as Blender's shading pop-over gives it. */
export const colourItems = (v: Viewer): MenuButtonItem[] =>
	colourChoices().map((c) => ({ id: c.value, label: c.label, description: c.description, checked: v.space.colour === c.value, onclick: () => (v.space.colour = c.value) }));

/** The Viewport Overlays pop-over's: the floor, its axes, and Statistics. */
export const overlayItems = (v: Viewer): MenuButtonItem[] => [
	{ id: 'floor', label: t('Floor'), description: tip('The floor’s grid'), checked: v.space.floor, onclick: () => (v.space.floor = !v.space.floor) },
	{ id: 'axes', label: t('Axes'), description: tip('The floor’s X and Y axes'), checked: v.space.axes, onclick: () => (v.space.axes = !v.space.axes) },
	{ id: 'stats', label: t('Statistics'), description: tip('Its parts, points, edges, faces and triangles, over the view'), separator: true, checked: v.space.stats, onclick: () => (v.space.stats = !v.space.stats) }
];

/** The header's browser: a Preview's geometry, what was opened this session and the latest runs'
    geometry results. */
export function browseMenu(v: Viewer): BrowserMenu {
	const items: BrowserEntry[] = [
		{
			group: t('Preview'), id: 'preview', label: t('Follow Previews'), icon: 'lucide:eye', checked: v.space.follow,
			description: lastViewablePreview.value ? tip('Now: {workflow}', { workflow: lastViewablePreview.workflow || lastViewablePreview.node }) : tip('No Preview has shown geometry yet'),
			onclick: v.follow
		}
	];
	opened.list.forEach((o) => items.push({
		group: t('Opened', null, 'state'), kind: 'opened',
		id: `o:${o.path ?? (o.geometry ? viewRef(o.geometry) : '')}`,
		label: viewableName(o) || (isMaterial(o.geometry) ? t('Material') : t('Geometry')),
		icon: o.path ? 'lucide:file-box' : 'lucide:box',
		description: o.path ?? o.from?.workflow ?? undefined,
		checked: showing(v.space, o),
		onclick: () => v.showOpened(o)
	}));
	runResults().forEach((r) => {
		const o = { path: null, geometry: r.geometry, from: r.from };
		items.push({
			group: t('Run Results'), kind: 'result',
			id: `r:${viewRef(r.geometry)}`,
			label: r.from.output || t('Geometry'),
			icon: 'lucide:square-arrow-out-up-right',
			description: r.from.workflow,
			checked: showing(v.space, o),
			onclick: () => v.showOpened(o)
		});
	});
	return {
		create: [],
		// Following Previews first, as it's what's chosen most.
		recent: [items[0], ...items.filter((e) => e.kind === 'opened').slice(0, RECENT)],
		all: items,
		kinds: viewerKinds()
	};
}

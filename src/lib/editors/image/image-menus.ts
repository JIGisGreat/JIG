/* The Image Viewer's menus (docs/editors/image-viewer.md#menus-and-keys): Image, View, the
   header's browser and Display Channels, built from what the viewer gives them, so its
   component holds only state. */

import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { RECENT, viewerKinds } from '#lib/app/browser-entries.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { imageItems, lastPreview, thumbUrl } from '#lib/graph/images.svelte.ts';
import { imageResources, thumbnailUrl } from '#lib/editors/assets/images.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { shown } from '#lib/app/picture-urls.ts';
import { baseName, canShowInFileBrowser, rawUrl, showInFileBrowser } from '../files/files.svelte.ts';
import { opened, runResults, type Channels, type ImageFrom, type ImageSpace, type Opened } from './image-space.svelte.ts';
import { MAX_ZOOM, MIN_ZOOM } from './image-view.ts';

/** What the menus act through. */
export interface Viewer {
	area: string;
	space: ImageSpace;
	shown: { ref: string | null; path: string | null; from: ImageFrom | null };
	open: () => void;
	saveAs: () => void;
	close: () => void;
	home: (exact: boolean) => void;
	zoomTo: (zoom: number) => void;
	zoomBy: (step: number) => void;
	showOpened: (o: Opened) => void;
	follow: () => void;
}

export const channelChoices = (): { value: Channels; label: string; icon: string }[] => [
	{ value: 'colour_alpha', label: t('Colour and Alpha'), icon: 'lucide:image' },
	{ value: 'colour', label: t('Colour'), icon: 'lucide:palette' },
	{ value: 'alpha', label: t('Alpha'), icon: 'lucide:square-dashed' },
	{ value: 'r', label: t('Red'), icon: 'lucide:circle' },
	{ value: 'g', label: t('Green'), icon: 'lucide:circle' },
	{ value: 'b', label: t('Blue'), icon: 'lucide:circle' }
];

export const channelItems = (v: Viewer): MenuButtonItem[] =>
	channelChoices().map((c) => ({ id: c.value, label: c.label, icon: c.icon, checked: v.space.channels === c.value, onclick: () => (v.space.channels = c.value) }));

export function imageMenu(v: Viewer): MenuButtonItem[] {
	const { ref, path } = v.shown;
	const kept = ref ? imageItems(ref).filter((i) => i.id === 'copy' || i.id === 'keep') : [];
	return [
		{ id: 'open', label: t('Open…'), icon: 'lucide:folder-open', keys: t('Alt+O', null, 'key'), onclick: v.open },
		{ id: 'save_as', label: t('Save As…'), icon: 'lucide:save', keys: t('Shift+Alt+S', null, 'key'), disabled: !ref, onclick: v.saveAs },
		...kept.map((i, n) => ({ ...i, separator: n === 0 })),
		...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', separator: !kept.length, disabled: !path, onclick: () => path && void showInFileBrowser(path, false) }] : []),
		{ id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, disabled: !ref && !path, onclick: v.close }
	];
}

/** Blender's fractional zooms, View › Fractional Zoom. */
const RATIOS = [8, 4, 2, 1, 1 / 2, 1 / 4, 1 / 8];

export function viewMenu(v: Viewer): MenuButtonItem[] {
	const ratio = (z: number) => (z >= 1 ? `${z}:1` : `1:${1 / z}`);
	return [
		{ id: 'toolbar', label: t('Toolbar'), keys: t('T', null, 'key'), checked: v.space.toolbar, onclick: () => (v.space.toolbar = !v.space.toolbar) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: v.space.sidebar, onclick: () => (v.space.sidebar = !v.space.sidebar) },
		{ id: 'follow', label: t('Follow Previews'), icon: 'lucide:eye', separator: true, checked: v.space.follow, description: tip('Show the image a Preview showed last, in any workflow, as it changes'), onclick: () => (v.space.follow ? (v.space.follow = false) : v.follow()) },
		{ id: 'all', label: t('Frame All'), separator: true, keys: t('Home', null, 'key'), onclick: () => v.home(false) },
		{ id: 'fit', label: t('Frame All Fit'), keys: t('Shift+Home', null, 'key'), onclick: () => v.home(true) },
		{ id: 'in', label: t('Zoom In'), keys: t('Numpad +', null, 'key'), disabled: (v.space.zoom ?? 1) >= MAX_ZOOM, onclick: () => v.zoomBy(1.25) },
		{ id: 'out', label: t('Zoom Out'), keys: t('Numpad -', null, 'key'), disabled: (v.space.zoom ?? 1) <= MIN_ZOOM, onclick: () => v.zoomBy(1 / 1.25) },
		{
			id: 'ratio', label: t('Fractional Zoom'),
			children: RATIOS.map((z) => ({ id: String(z), label: t('Zoom {ratio}', { ratio: ratio(z) }), keys: z === 1 ? t('Numpad 1', null, 'key') : undefined, onclick: () => v.zoomTo(z) }))
		},
		{ id: 'channels', label: t('Display Channels'), separator: true, children: channelItems(v) },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(v.area) }
	];
}

/** Files the browser draws as they are, for the browser's details; others (an EXR, a TIFF) only
    once the viewer has read them in. */
const DRAWN = /\.(png|jpe?g|webp|gif|bmp|avif)$/i;

/** An image's picture for the browser's details: a reference's made small, or a file's own. */
const pictureOf = (o: Opened) => (): string | undefined =>
	o.ref ? thumbUrl(o.ref, 256) : o.path && DRAWN.test(o.path) ? shown(rawUrl(o.path)) : undefined;

/** The header's browser: a Preview's image, those opened this session, the latest runs'
    results and the image resources, each with its picture while it's pointed at. */
export function browseMenu(v: Viewer): BrowserMenu {
	const items: BrowserEntry[] = [
		{
			group: t('Preview'), id: 'preview', label: t('Follow Previews'), icon: 'lucide:eye', checked: v.space.follow,
			picture: () => (lastPreview.ref ? thumbUrl(lastPreview.ref, 256) : undefined),
			description: lastPreview.ref ? tip('Now: {workflow}', { workflow: lastPreview.workflow || lastPreview.node }) : tip('No Preview has shown an image yet'),
			onclick: v.follow
		}
	];
	const here = (o: Opened) => !v.space.follow && (o.path ? o.path === v.space.path : !v.space.path && o.ref === v.space.ref);
	opened.list.forEach((o) => items.push({
		group: t('Opened', null, 'state'), kind: 'opened',
		id: `o:${o.path ?? o.ref}`,
		label: o.from?.name || (o.path ? baseName(o.path) : (o.ref ?? '')),
		icon: o.path ? 'lucide:file-image' : 'lucide:image',
		description: o.path ?? o.ref ?? undefined,
		picture: pictureOf(o),
		checked: here(o),
		onclick: () => v.showOpened(o)
	}));
	runResults().forEach((r) => items.push({
		group: t('Run Results'), kind: 'result',
		id: `r:${r.ref}`,
		label: r.from.output || r.ref,
		icon: 'lucide:square-arrow-out-up-right',
		description: r.from.workflow,
		picture: pictureOf({ path: null, ref: r.ref, from: r.from }),
		checked: here({ path: null, ref: r.ref, from: r.from }),
		onclick: () => v.showOpened({ path: null, ref: r.ref, from: r.from })
	}));
	imageResources.list.forEach((r) => items.push({
		group: t('Resources'), kind: 'resource',
		id: `k:${r.key}`,
		label: r.name,
		icon: 'lucide:image',
		description: r.description || undefined,
		picture: () => thumbnailUrl(r.key),
		checked: here({ path: null, ref: r.key, from: null }),
		onclick: () => v.showOpened({ path: null, ref: r.key, from: { name: r.name, resource: true } })
	}));
	return {
		create: [],
		// Following Previews first, as it's what's chosen most.
		recent: [items[0], ...items.filter((e) => e.kind === 'opened').slice(0, RECENT)],
		all: items,
		kinds: viewerKinds()
	};
}

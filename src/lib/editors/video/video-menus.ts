/* The Media Player's menus (docs/editors/video-player.md#menus-and-keys): Clip, View, Playback
   (In and Out's items from `clip-marks.ts`),
   the header's browser and Display Channels, built from what the player gives them, so its
   component holds only state. */

import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { RECENT, viewerKinds } from '#lib/app/browser-entries.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { lastMediaPreview } from '#lib/graph/media.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { baseName, canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
import { MAX_ZOOM, MIN_ZOOM } from '../image/image-view.ts';
import { goItems, markItems } from './clip-marks.ts';
import type { Player } from './player.svelte.ts';
import { opened, runResults, showing, type Opened, type Shown, type VideoChannels, type VideoSpace } from './video-space.svelte.ts';

/** What the menus act through. */
export interface Viewer {
	area: string;
	space: VideoSpace;
	shown: Shown;
	player: Player;
	open: () => void;
	close: () => void;
	home: (exact: boolean) => void;
	zoomTo: (zoom: number) => void;
	zoomBy: (step: number) => void;
	showOpened: (o: Opened) => void;
	follow: () => void;
}

export const channelChoices = (): { value: VideoChannels; label: string; icon: string }[] => [
	{ value: 'colour', label: t('Colour'), icon: 'lucide:palette' },
	{ value: 'r', label: t('Red'), icon: 'lucide:circle' },
	{ value: 'g', label: t('Green'), icon: 'lucide:circle' },
	{ value: 'b', label: t('Blue'), icon: 'lucide:circle' }
];

export const channelItems = (v: Viewer): MenuButtonItem[] =>
	channelChoices().map((c) => ({ id: c.value, label: c.label, icon: c.icon, checked: v.space.channels === c.value, onclick: () => (v.space.channels = c.value) }));

export function clipMenu(v: Viewer): MenuButtonItem[] {
	const { path, value } = v.shown;
	return [
		{ id: 'open', label: t('Open…'), icon: 'lucide:folder-open', keys: t('Alt+O', null, 'key'), onclick: v.open },
		...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', separator: true, disabled: !path, onclick: () => path && void showInFileBrowser(path, false) }] : []),
		...markItems(v),
		{ id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, disabled: !value, onclick: v.close }
	];
}

/** Blender's fractional zooms, View › Fractional Zoom. */
const RATIOS = [8, 4, 2, 1, 1 / 2, 1 / 4, 1 / 8];

export function viewMenu(v: Viewer): MenuButtonItem[] {
	const ratio = (z: number) => (z >= 1 ? `${z}:1` : `1:${1 / z}`);
	return [
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: v.space.sidebar, onclick: () => (v.space.sidebar = !v.space.sidebar) },
		{ id: 'follow', label: t('Follow Previews'), icon: 'lucide:eye', separator: true, checked: v.space.follow, description: tip('Play the Media a Preview showed last, in any workflow, as it changes'), onclick: () => (v.space.follow ? (v.space.follow = false) : v.follow()) },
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

export function playbackMenu(v: Viewer): MenuButtonItem[] {
	const p = v.player;
	const none = !v.shown.value;
	return [
		{ id: 'play', label: p.playing ? t('Pause') : t('Play'), icon: p.playing ? 'lucide:pause' : 'lucide:play', keys: t('Space', null, 'key'), disabled: none, onclick: () => p.toggle() },
		{ id: 'start', label: t('Jump to Start'), icon: 'lucide:skip-back', separator: true, keys: t('Shift+Left', null, 'key'), disabled: none, onclick: () => p.toStart() },
		{ id: 'back', label: t('Previous Frame'), icon: 'lucide:step-back', keys: t('Left', null, 'key'), disabled: none, onclick: () => p.step(-1) },
		{ id: 'on', label: t('Next Frame'), icon: 'lucide:step-forward', keys: t('Right', null, 'key'), disabled: none, onclick: () => p.step(1) },
		{ id: 'end', label: t('Jump to End'), icon: 'lucide:skip-forward', keys: t('Shift+Right', null, 'key'), disabled: none, onclick: () => p.toEnd() },
		...goItems(v),
		{ id: 'loop', label: t('Loop'), icon: 'lucide:repeat', separator: true, checked: v.space.loop, onclick: () => (v.space.loop = !v.space.loop) },
		{ id: 'mute', label: t('Mute'), icon: 'lucide:volume-x', checked: v.space.muted, onclick: () => (v.space.muted = !v.space.muted) }
	];
}

/** The right-click over the frame: Play, Show in File Browser and Display Channels. */
export function frameMenu(v: Viewer): MenuButtonItem[] {
	const path = v.shown.path;
	return [
		...playbackMenu(v).filter((i) => i.id === 'play'),
		...(path && canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', separator: true, onclick: () => void showInFileBrowser(path, false) }] : []),
		{ id: 'channels', label: t('Display Channels'), separator: true, children: channelItems(v) }
	];
}

/** The header's browser: a Preview's Media, what was opened this session and the latest runs'
    Media results. */
export function browseMenu(v: Viewer): BrowserMenu {
	const items: BrowserEntry[] = [
		{
			group: t('Preview'), id: 'preview', label: t('Follow Previews'), icon: 'lucide:eye', checked: v.space.follow,
			description: lastMediaPreview.value ? tip('Now: {workflow}', { workflow: lastMediaPreview.workflow || lastMediaPreview.node }) : tip('No Preview has shown Media yet'),
			onclick: v.follow
		}
	];
	opened.list.forEach((o) => items.push({
		group: t('Opened', null, 'state'), kind: 'opened',
		id: `o:${o.path ?? JSON.stringify(o.media)}`,
		label: o.from?.name || (o.path ? baseName(o.path) : t('Media')),
		icon: o.path ? 'lucide:file-video' : 'lucide:clapperboard',
		description: o.path ?? o.from?.workflow ?? undefined,
		checked: showing(v.space, o),
		onclick: () => v.showOpened(o)
	}));
	runResults().forEach((r) => {
		const o = { path: null, media: r.media, from: r.from };
		items.push({
			group: t('Run Results'), kind: 'result',
			id: `r:${JSON.stringify(r.media)}`,
			label: r.from.output || t('Media'),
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

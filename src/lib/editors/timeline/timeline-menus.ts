/* The Timeline's menus and the actions behind its keys (docs/editors/timeline.md#menus-and-keys):
   View, Marker and Playback, a marker's right-click and the header's browser, built from the
   `Timeline` they act through. */

import type { BrowserMenu } from '#lib/components/data-block-browser.ts';
import { openedFiles } from '#lib/app/browser-entries.ts';
import { areaMenu, footerItem } from '#lib/app/area-menu.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { changeMarkers, changeSequence, removeMarkers } from '../sequencer/sequence-edits.ts';
import { opened } from '../sequencer/sequencer-space.svelte.ts';
import { cuts } from '../sequencer/strips.ts';
import { markerAdding, unitItems } from './time-items.ts';
import type { Timeline } from './timeline.svelte.ts';

/** OpenTimelineIO's marker colours, which the engine keeps (`MARKER_COLOURS`). */
export const markerColours = (): { value: string; label: string }[] => [
	{ value: 'red', label: t('Red') },
	{ value: 'pink', label: t('Pink') },
	{ value: 'orange', label: t('Orange') },
	{ value: 'yellow', label: t('Yellow') },
	{ value: 'green', label: t('Green') },
	{ value: 'cyan', label: t('Cyan') },
	{ value: 'blue', label: t('Blue') },
	{ value: 'purple', label: t('Purple') },
	{ value: 'magenta', label: t('Magenta') },
	{ value: 'black', label: t('Black') },
	{ value: 'white', label: t('White') }
];

export const removeChosen = (tl: Timeline) => void removeMarkers(tl, tl.chosen());

/** F2 or a double-click: the active marker's name typed in place. */
export function rename(tl: Timeline): void {
	const id = tl.space.active ?? tl.chosen()[0];
	if (id) tl.renaming = id;
}

/** Ctrl+Home and Ctrl+End, as Blender's Set Start and End Frame: the range from or to the playhead. */
export function setRange(tl: Timeline, side: 'start' | 'end'): void {
	if (!tl.info) return;
	const f = tl.player.frame;
	void changeSequence(tl, side === 'start' ? { start: f } : { end: f + 1 });
}

export function markerMenu(tl: Timeline): MenuButtonItem[] {
	const none = !tl.chosen().length;
	const colour = tl.active?.colour;
	return [
		...markerAdding(tl, tl.player),
		{ id: 'move', label: t('Move'), icon: 'lucide:move', separator: true, keys: t('G', null, 'key'), disabled: none, onclick: () => tl.grab() },
		{ id: 'rename', label: t('Rename…'), icon: 'lucide:pencil', keys: t('F2', null, 'key'), disabled: none, onclick: () => rename(tl) },
		{
			id: 'colour', label: t('Colour'), icon: 'lucide:palette', disabled: none,
			children: markerColours().map((c) => ({ id: c.value, label: c.label, checked: colour === c.value, onclick: () => void changeMarkers(tl, t('Change Colour'), tl.chosen(), { colour: c.value }) }))
		},
		{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), disabled: none, onclick: () => removeChosen(tl) },
		{ id: 'all', label: t('Select All'), separator: true, keys: t('A', null, 'key'), disabled: !tl.info?.markers.length, onclick: () => tl.selectAll() },
		{ id: 'none', label: t('Select None'), keys: t('Alt+A', null, 'key'), disabled: none, onclick: () => tl.selectNone() }
	];
}

export function viewMenu(tl: Timeline, area: AreaLeaf): MenuButtonItem[] {
	const s = tl.space;
	return [
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: s.sidebar, onclick: () => (s.sidebar = !s.sidebar) },
		footerItem(area),
		...unitItems(s),
		{ id: 'all', label: t('Frame All'), separator: true, keys: t('Home', null, 'key'), onclick: () => tl.frameAll() },
		{ id: 'in', label: t('Zoom In'), keys: t('Numpad +', null, 'key'), onclick: () => tl.zoomBy(1.25) },
		{ id: 'out', label: t('Zoom Out'), keys: t('Numpad -', null, 'key'), onclick: () => tl.zoomBy(1 / 1.25) },
		{ id: 'snap', label: t('Snapping'), icon: 'lucide:magnet', separator: true, keys: t('Shift+Tab', null, 'key'), checked: s.snap, onclick: () => (s.snap = !s.snap) },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
	];
}

export function playbackMenu(tl: Timeline): MenuButtonItem[] {
	const p = tl.player;
	const none = !tl.info;
	const at = cuts(tl.info?.strips ?? []);
	return [
		{ id: 'play', label: p.playing ? t('Pause') : t('Play'), icon: p.playing ? 'lucide:pause' : 'lucide:play', keys: t('Space', null, 'key'), disabled: none, onclick: () => p.toggle() },
		{ id: 'start', label: t('Jump to Start'), icon: 'lucide:skip-back', separator: true, keys: t('Shift+Left', null, 'key'), disabled: none, onclick: () => p.toStart() },
		{ id: 'back', label: t('Previous Frame'), icon: 'lucide:step-back', keys: t('Left', null, 'key'), disabled: none, onclick: () => p.step(-1) },
		{ id: 'on', label: t('Next Frame'), icon: 'lucide:step-forward', keys: t('Right', null, 'key'), disabled: none, onclick: () => p.step(1) },
		{ id: 'end', label: t('Jump to End'), icon: 'lucide:skip-forward', keys: t('Shift+Right', null, 'key'), disabled: none, onclick: () => p.toEnd() },
		{ id: 'prev-cut', label: t('Previous Cut'), separator: true, keys: t('Down', null, 'key'), disabled: !at.length, onclick: () => p.jump(at, -1) },
		{ id: 'next-cut', label: t('Next Cut'), keys: t('Up', null, 'key'), disabled: !at.length, onclick: () => p.jump(at, 1) },
		{ id: 'set-start', label: t('Set Start Frame'), separator: true, keys: t('Ctrl+Home', null, 'key'), disabled: none, description: tip('The range starts at the playhead'), onclick: () => setRange(tl, 'start') },
		{ id: 'set-end', label: t('Set End Frame'), keys: t('Ctrl+End', null, 'key'), disabled: none, description: tip('The range ends at the playhead'), onclick: () => setRange(tl, 'end') },
		{ id: 'mute', label: t('Mute Sound'), icon: 'lucide:volume-x', separator: true, checked: tl.space.muted, disabled: none, onclick: () => tl.doc?.setMuted(!tl.space.muted) }
	];
}

/** The header's browser: the sequences opened this session; choosing one pins it here. */
export function browseMenu(tl: Timeline): BrowserMenu {
	return openedFiles(opened.list, { icon: 'lucide:film', shown: tl.path, show: (path) => keep(tl, path), empty: t('No sequences opened') });
}

/** Show a sequence here whatever the Sequencer shows: pinned to it. */
export function keep(tl: Timeline, path: string): void {
	tl.space.pinned = true;
	tl.space.path = path;
}

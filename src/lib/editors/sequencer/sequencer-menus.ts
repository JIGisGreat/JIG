/* The Video Sequencer's menus and the actions behind its keys (docs/editors/sequencer.md#menus-and-keys):
   Sequence, View, Select, Add, Strip, Marker and Playback, the header's browser and a strip's
   right-click, built from what the editor gives them, so its component holds only state. */

import type { BrowserMenu } from '#lib/components/data-block-browser.ts';
import { openedFiles } from '#lib/app/browser-entries.ts';
import { areaMenu, footerItem } from '#lib/app/area-menu.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { engineText, type EngineMessage } from '#lib/app/errors.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { IMAGE_EXTENSIONS, chooseFile } from '../files/file-dialog.svelte.ts';
import { baseName, parent, canShowInFileBrowser, showInFileBrowser, wholePath } from '../files/files.svelte.ts';
import { isPicturePath } from '../image/image-space.svelte.ts';
import { isMediaPath, MEDIA_EXTENSIONS } from '../video/video-space.svelte.ts';
import { MAX_ZOOM, MIN_ZOOM } from '../image/image-view.ts';
import type { PreviewView } from './preview-view.svelte.ts';
import { addStrips, addTransition, changeStrips, newSequence, removeStrips, removeTransitions, splitStrips, type Adding } from './sequence-edits.ts';
import type { SequencePlayer } from './sequence-player.svelte.ts';
import { renderAsk } from './render-video.svelte.ts';
import { opened, SEQUENCE_EXTENSION, type ViewType } from './sequencer-space.svelte.ts';
import type { Sequencer } from './sequencer.svelte.ts';
import { cuts, isMidiPath, meeting, MIDI_EXTENSIONS, withLinked } from './strips.ts';
import type { TimelineView } from './timeline-view.svelte.ts';
import { markerAdding, unitItems } from '../timeline/time-items.ts';

/** What the menus act through. */
export interface Editing {
	area: string;
	leaf: AreaLeaf;
	sq: Sequencer;
	player: SequencePlayer;
	view: TimelineView;
	look: PreviewView;
	show: (path: string) => void;
	close: () => void;
}

/** The length of a cross-dissolve added, in frames: a second, as Blender's default effect. */
const DISSOLVE = 24;

// ── Sequences ────────────────────────────────────────────────────────────────

export function openSequenceFile(e: Editing): void {
	chooseFile({
		title: t('Open Sequence'), action: t('Open'), action_icon: 'lucide:folder-open', mode: 'open',
		extensions: [SEQUENCE_EXTENSION], start: (e.sq.path && parent(e.sq.path)) || undefined,
		onpick: (path) => e.show(path)
	});
}

export function newSequenceFile(e: Editing): void {
	chooseFile({
		title: t('New Sequence'), action: t('Create'), action_icon: 'lucide:plus', mode: 'save', name: 'sequence.otio', extension: SEQUENCE_EXTENSION,
		start: (e.sq.path && parent(e.sq.path)) || undefined,
		onpick: async (path) => {
			const made = await newSequence(parent(path) ?? '', baseName(path));
			if (made) e.show(made);
		}
	});
}

/** What Export gives: the list's path and what it couldn't hold, in English and as messages. */
interface Exported {
	path: string;
	left_out: string[];
	left_out_said: EngineMessage[];
}

/** Sequence › Export: the sequence as an edit decision list for another editor
    (docs/nodes/sequences.md#edit-decision-lists), what CMX 3600 left out said. */
export function exportSequence(e: Editing, format: 'otio' | 'cmx_3600'): void {
	const path = e.sq.path;
	if (!path) return;
	const extension = format === 'otio' ? SEQUENCE_EXTENSION : '.edl';
	const stem = baseName(path).replace(/\.otio$/i, '');
	chooseFile({
		title: t('Export Sequence'), action: t('Export'), action_icon: 'lucide:file-output', mode: 'save',
		// An .otio named apart from the sequence, so it isn't the sequence itself.
		name: format === 'otio' ? `${stem} export${extension}` : stem + extension, extension, extensions: [extension],
		start: parent(path) || undefined,
		onpick: async (file) => {
			const done = await engineCall<Exported>('POST', '/api/sequences/export', { path, format, file, if_exists: 'overwrite' });
			if (!done) return;
			report('info', rpt('Exported {name}', { name: baseName(done.path) }), {}, 3000);
			done.left_out.forEach((english, i) => report('warning', engineText(english, done.left_out_said[i]), {}, 8000));
		}
	});
}

/** Sequence › Render Video… (Ctrl+Alt+R): its dialog, over this area (`RenderDialog.svelte`). */
export function askRender(e: Editing): void {
	if (e.sq.path) renderAsk.area = e.area;
}

// ── Adding ───────────────────────────────────────────────────────────────────

/** Files added at a frame, in a channel: a video's movie with its sound, a sound, a picture; a
    clip dragged from a Media Player trimmed to its In and Out. */
export function addFiles(e: Editing, paths: string[], frame: number, channel = 1, kind: Adding['kind'] = 'file', trim?: Adding['trim']): void {
	const usable = paths.filter((p) => isMediaPath(p) || isPicturePath(p) || isMidiPath(p));
	if (!usable.length) return void report('info', rpt('Only video, sound, MIDI and picture files make strips.'), {}, 3000);
	void addStrips(e.sq, usable.map((source) => ({ kind, source, channel, trim })), frame);
}

function pick(e: Editing, title: string, extensions: string[], kind: Adding['kind']): void {
	chooseFile({
		title, action: t('Add'), action_icon: 'lucide:plus', mode: 'open', extensions,
		start: (e.sq.path && parent(e.sq.path)) || undefined,
		onpick: (path) => addFiles(e, [path], e.player.frame, 1, kind)
	});
}

/** Add › Cross-dissolve: between two strips selected that meet. */
function dissolve(e: Editing): void {
	const pair = meeting(e.sq.info?.strips ?? [], e.sq.picked);
	if (!pair) return void report('info', rpt('Select two strips that meet in a channel, one ending where the other starts.'), {}, 3000);
	const length = Math.max(2, Math.min(DISSOLVE, pair[0].length, pair[1].length));
	void addTransition(e.sq, pair[0].id, pair[1].id, length);
}

export function addMenu(e: Editing): MenuButtonItem[] {
	const none = !e.sq.info;
	return [
		{ id: 'movie', label: t('Movie…'), icon: 'lucide:film', disabled: none, description: tip('A video, with its sound in the audio channel of the same number'), onclick: () => pick(e, t('Add Movie'), MEDIA_EXTENSIONS, 'file') },
		{ id: 'sound', label: t('Sound…'), icon: 'lucide:audio-lines', disabled: none, description: tip('A file’s sound alone, or a MIDI file’s notes'), onclick: () => pick(e, t('Add Sound'), [...MEDIA_EXTENSIONS, ...MIDI_EXTENSIONS], 'sound') },
		{ id: 'image', label: t('Image…'), icon: 'lucide:image', disabled: none, onclick: () => pick(e, t('Add Image'), IMAGE_EXTENSIONS, 'file') },
		{ id: 'colour', label: t('Colour'), icon: 'lucide:square', disabled: none, separator: true, onclick: () => void addStrips(e.sq, [{ kind: 'colour', colour: '#808080', channel: 1 }], e.player.frame) },
		{ id: 'dissolve', label: t('Cross-dissolve'), icon: 'lucide:blend', separator: true, disabled: none || !meeting(e.sq.info?.strips ?? [], e.sq.picked), description: tip('Between two strips selected that meet'), onclick: () => dissolve(e) }
	];
}

// ── Strips ───────────────────────────────────────────────────────────────────

export const split = (e: Editing) => void splitStrips(e.sq, e.sq.chosen(), e.player.frame);
/** X: the strips selected, or the cross-dissolve chosen. */
export function remove(e: Editing): void {
	const x = e.sq.transition;
	if (x) void removeTransitions(e.sq, [x.id]);
	else void removeStrips(e.sq, e.sq.chosen());
}

export function mute(e: Editing, on: boolean): void {
	const ids = e.sq.chosen();
	if (ids.length) void changeStrips(e.sq, on ? t('Mute Strips') : t('Unmute Strips'), ids, { mute: on });
}

function linking(e: Editing, on: boolean): void {
	const ids = e.sq.chosen();
	if (ids.length) void changeStrips(e.sq, on ? t('Link Strips') : t('Unlink Strips'), ids, { linked: on });
}

/** The cross-dissolve chosen, or those touching the strips selected. */
const dissolvesOf = (e: Editing) => {
	if (e.sq.transition) return [e.sq.transition.id];
	const ids = withLinked(e.sq.info?.strips ?? [], e.sq.chosen());
	return (e.sq.info?.transitions ?? []).filter((x) => ids.has(x.a) || ids.has(x.b)).map((x) => x.id);
};

export function stripMenu(e: Editing): MenuButtonItem[] {
	const none = !e.sq.chosen().length;
	const one = e.sq.active;
	const gone = dissolvesOf(e);
	return [
		{ id: 'move', label: t('Move'), icon: 'lucide:move', keys: t('G', null, 'key'), disabled: none, onclick: () => e.view.grab() },
		{ id: 'split', label: t('Split'), icon: 'lucide:scissors', keys: t('K', null, 'key'), disabled: !e.sq.info?.strips.length, description: tip('Cut the strips selected at the playhead, or every strip there when none is'), onclick: () => split(e) },
		{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), disabled: none && !e.sq.transition, onclick: () => remove(e) },
		{ id: 'mute', label: t('Mute'), icon: 'lucide:eye-off', separator: true, keys: t('H', null, 'key'), disabled: none, onclick: () => mute(e, true) },
		{ id: 'unmute', label: t('Unmute'), icon: 'lucide:eye', keys: t('Alt+H', null, 'key'), disabled: none, onclick: () => mute(e, false) },
		{ id: 'link', label: t('Link'), icon: 'lucide:link', separator: true, disabled: e.sq.chosen().length < 2, description: tip('Move, trim, cut and delete them together'), onclick: () => linking(e, true) },
		{ id: 'unlink', label: t('Unlink'), icon: 'lucide:unlink', disabled: none, onclick: () => linking(e, false) },
		{ id: 'dissolves', label: t('Remove Cross-dissolves'), icon: 'lucide:blend', separator: true, disabled: !gone.length, onclick: () => void removeTransitions(e.sq, gone) },
		...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', separator: true, disabled: !one?.source, onclick: () => one?.source && void showFile(one.source) }] : [])
	];
}

async function showFile(source: string): Promise<void> {
	await showInFileBrowser(await wholePath(source), false);
}

export function selectMenu(e: Editing): MenuButtonItem[] {
	return [
		{ id: 'all', label: t('All'), keys: t('A', null, 'key'), onclick: () => e.sq.selectAll() },
		{ id: 'none', label: t('None'), keys: t('Alt+A', null, 'key'), onclick: () => e.sq.selectNone() },
		{ id: 'invert', label: t('Invert'), keys: t('Ctrl+I', null, 'key'), onclick: () => e.sq.invert() }
	];
}

// ── View and playback ────────────────────────────────────────────────────────

export const viewTypes = (): { value: ViewType; label: string; icon: string }[] => [
	{ value: 'sequencer', label: t('Sequencer'), icon: 'lucide:rows-3' },
	{ value: 'preview', label: t('Preview'), icon: 'lucide:monitor-play' },
	{ value: 'both', label: t('Sequencer & Preview'), icon: 'lucide:panel-top' }
];

export function viewMenu(e: Editing): MenuButtonItem[] {
	const s = e.sq.space;
	return [
		{ id: 'toolbar', label: t('Toolbar'), keys: t('T', null, 'key'), checked: s.toolbar, onclick: () => (s.toolbar = !s.toolbar) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: s.sidebar, onclick: () => (s.sidebar = !s.sidebar) },
		footerItem(e.leaf),
		...viewTypes().map((v, i) => ({ id: v.value, label: v.label, icon: v.icon, separator: i === 0, checked: s.view === v.value, onclick: () => (s.view = v.value) })),
		...unitItems(s),
		{ id: 'all', label: t('Frame All'), separator: true, keys: t('Home', null, 'key'), onclick: () => e.view.frameAll() },
		{ id: 'selected', label: t('Frame Selected'), keys: t('Numpad .', null, 'key'), disabled: !s.selected.length, onclick: () => e.view.frameSelected() },
		{ id: 'in', label: t('Zoom In'), keys: t('Numpad +', null, 'key'), onclick: () => e.view.zoomBy(1.25) },
		{ id: 'out', label: t('Zoom Out'), keys: t('Numpad -', null, 'key'), onclick: () => e.view.zoomBy(1 / 1.25) },
		{ id: 'look', label: t('Preview'), icon: 'lucide:monitor-play', separator: true, disabled: s.view === 'sequencer', children: previewItems(e) },
		{ id: 'snap', label: t('Snapping'), icon: 'lucide:magnet', separator: true, keys: t('Shift+Tab', null, 'key'), checked: s.snap, onclick: () => (s.snap = !s.snap) },
		{ id: 'thumbnails', label: t('Thumbnails'), icon: 'lucide:images', description: tip('Movies and pictures drawn with their frames along them, once the channels are tall enough (Ctrl+middle-drag up)'), checked: s.thumbnails, onclick: () => (s.thumbnails = !s.thumbnails) },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(e.area) }
	];
}

/** Blender's fractional zooms, as the Media Player's. */
const RATIOS = [8, 4, 2, 1, 1 / 2, 1 / 4, 1 / 8];

/** View › Preview: its Frame All, zooms and Fractional Zoom, the keys working over it. */
function previewItems(e: Editing): MenuButtonItem[] {
	const zoom = e.look.shown?.zoom ?? 1;
	const ratio = (z: number) => (z >= 1 ? `${z}:1` : `1:${1 / z}`);
	return [
		{ id: 'all', label: t('Frame All'), keys: t('Home', null, 'key'), onclick: () => e.look.home() },
		{ id: 'in', label: t('Zoom In'), keys: t('Numpad +', null, 'key'), disabled: zoom >= MAX_ZOOM, onclick: () => e.look.zoomBy(1.25) },
		{ id: 'out', label: t('Zoom Out'), keys: t('Numpad -', null, 'key'), disabled: zoom <= MIN_ZOOM, onclick: () => e.look.zoomBy(1 / 1.25) },
		...RATIOS.map((z, i) => ({ id: String(z), label: t('Zoom {ratio}', { ratio: ratio(z) }), separator: i === 0, keys: z === 1 ? t('Numpad 1', null, 'key') : undefined, onclick: () => e.look.zoomTo(z) }))
	];
}

export function playbackMenu(e: Editing): MenuButtonItem[] {
	const p = e.player;
	const none = !e.sq.info?.strips.length;
	const at = cuts(e.sq.info?.strips ?? []);
	return [
		{ id: 'play', label: p.playing ? t('Pause') : t('Play'), icon: p.playing ? 'lucide:pause' : 'lucide:play', keys: t('Space', null, 'key'), disabled: none, onclick: () => p.toggle() },
		{ id: 'start', label: t('Jump to Start'), icon: 'lucide:skip-back', separator: true, keys: t('Shift+Left', null, 'key'), onclick: () => p.toStart() },
		{ id: 'back', label: t('Previous Frame'), icon: 'lucide:step-back', keys: t('Left', null, 'key'), onclick: () => p.step(-1) },
		{ id: 'on', label: t('Next Frame'), icon: 'lucide:step-forward', keys: t('Right', null, 'key'), onclick: () => p.step(1) },
		{ id: 'end', label: t('Jump to End'), icon: 'lucide:skip-forward', keys: t('Shift+Right', null, 'key'), onclick: () => p.toEnd() },
		{ id: 'prev-cut', label: t('Previous Cut'), separator: true, keys: t('Down', null, 'key'), disabled: none, onclick: () => p.jump(at, -1) },
		{ id: 'next-cut', label: t('Next Cut'), keys: t('Up', null, 'key'), disabled: none, onclick: () => p.jump(at, 1) },
		{ id: 'mute', label: t('Mute Sound'), icon: 'lucide:volume-x', separator: true, checked: e.sq.space.muted, disabled: !e.sq.doc, onclick: () => e.sq.doc?.setMuted(!e.sq.space.muted) }
	];
}

export const markerMenu = (e: Editing): MenuButtonItem[] => markerAdding(e.sq, e.player);

export function sequenceMenu(e: Editing): MenuButtonItem[] {
	const path = e.sq.path;
	return [
		{ id: 'new', label: t('New…'), icon: 'lucide:plus', onclick: () => newSequenceFile(e) },
		{ id: 'open', label: t('Open…'), icon: 'lucide:folder-open', keys: t('Alt+O', null, 'key'), onclick: () => openSequenceFile(e) },
		{ id: 'export', label: t('Export'), icon: 'lucide:file-output', separator: true, disabled: !path, children: [
			{ id: 'otio', label: t('OpenTimelineIO (.otio)…'), description: tip('Everything in it, for editors that read OpenTimelineIO'), onclick: () => exportSequence(e, 'otio') },
			{ id: 'cmx', label: t('CMX 3600 EDL (.edl)…'), description: tip('V1’s picture, for editors that read edit decision lists; what it can’t hold is said'), onclick: () => exportSequence(e, 'cmx_3600') }
		] },
		{ id: 'render', label: t('Render Video…'), icon: 'lucide:clapperboard', keys: t('Ctrl+Alt+R', null, 'key'), disabled: !path, description: tip('The sequence as a video file, made by a run you can follow and stop'), onclick: () => askRender(e) },
		...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', separator: true, disabled: !path, onclick: () => path && void showInFileBrowser(path, false) }] : []),
		{ id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, disabled: !path, onclick: e.close }
	];
}

/** The header's browser: the sequences opened this session. */
export function browseMenu(e: Editing): BrowserMenu {
	return openedFiles(opened.list, { icon: 'lucide:film', shown: e.sq.path, show: (path) => e.show(path), empty: t('No sequences opened') });
}

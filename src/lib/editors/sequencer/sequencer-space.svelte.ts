/* What a Video Sequencer shows (docs/editors/sequencer.md): the area's state (the sequence, its
   view type as Blender's Sequencer, Preview and Sequencer & Preview, the strips or the
   cross-dissolve selected, the
   frame played to, where the channels and the Preview are looked at and how tall the channels
   are, its units, Snapping, Thumbnails and Proxy Size, the toolbar and its tool, Render Video's
   settings for each sequence), the sequences
   opened this session, and opening a sequence in a Video Sequencer as Preferences › Open
   Editors says. */

import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { layout, shownAreas, space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import type { Units } from '../timeline/time-units.ts';
import type { RenderSettings } from './render-video.svelte.ts';

/** A sequence's file. */
export const SEQUENCE_EXTENSION = '.otio';

export const isSequencePath = (path: string): boolean => path.toLowerCase().endsWith(SEQUENCE_EXTENSION);

/** Blender's view types: the channels, the frame, or both, the frame above. */
export type ViewType = 'sequencer' | 'preview' | 'both';

/** The toolbar's tools, Blender's: Select, and Blade, which cuts the strip clicked where it's clicked. */
export type SequencerTool = 'select' | 'blade';

/** A channel's height in rem: to start with, and the least and most. */
export const CHANNEL = 1.75;
export const MIN_CHANNEL = 1.25;
export const MAX_CHANNEL = 8;
/** The least height, in rem, at which movies and pictures are drawn with thumbnails. */
export const THUMBNAIL_CHANNEL = 2.5;

export interface SequencerSpace extends Record<string, unknown> {
	/** The sequence shown, the engine's full path. */
	path: string | null;
	view: ViewType;
	/** The strips selected, and the active one, whose fields the sidebar shows. */
	selected: string[];
	active: string | null;
	/** The cross-dissolve chosen in place of strips, whose fields the sidebar shows. */
	transition: string | null;
	/** The frame played to, from 0. */
	frame: number;
	/** Pixels a frame, at Resolution Scale 1, and the frame at the channels' left edge. */
	zoom: number;
	scroll: number;
	/** A channel's height in rem, Blender's vertical zoom. */
	channel: number;
	/** The video channels' share of the channels' height, the audio channels' the rest. */
	split: number;
	/** The Preview's share of the area's height, in Sequencer & Preview. */
	preview: number;
	/** The Preview's zoom and the frame's point at its centre, as the Media Player's; null fits
	    it to the Preview (Home). */
	look: { zoom: number; x: number; y: number } | null;
	/** What its ruler counts in: frames, seconds or steps. */
	units: Units;
	snap: boolean;
	/** Movie and image strips drawn with their frames along them, once tall enough. */
	thumbnails: boolean;
	muted: boolean;
	/** The proxies' size in percent: 25, 50, 75 or 100, or 0 for the smallest at least 640 wide. */
	proxy: number;
	sidebar: boolean;
	tab: string;
	toolbar: boolean;
	tool: SequencerTool;
	/** Render Video's settings, by sequence, as chosen last (`render-video.svelte.ts`). */
	renders?: Record<string, Partial<RenderSettings>>;
}

export function sequencerSpace(area: AreaLeaf): SequencerSpace {
	return areaSpace<SequencerSpace>(area, 'sequencer', () => ({
		path: null, view: 'both', selected: [], active: null, transition: null, frame: 0, zoom: 4, scroll: -5, channel: CHANNEL, split: 0.6, preview: 0.5, look: null,
		units: 'frames', snap: true, thumbnails: true, muted: false, proxy: 0, sidebar: false, tab: 'strip', toolbar: true, tool: 'select'
	}));
}

/** The sequences opened this session, newest first: the header's browser. */
export const opened = $state<{ list: string[] }>({ list: [] });

export function remember(path: string): void {
	opened.list = [path, ...opened.list.filter((p) => p !== path)].slice(0, 20);
}

/** Show a sequence in an area, from its start, nothing selected. */
export function showSequence(area: AreaLeaf, path: string): void {
	const s = sequencerSpace(area);
	if (s.path !== path) {
		s.path = path;
		s.selected = [];
		s.active = null;
		s.transition = null;
		s.frame = 0;
		s.scroll = -5;
		s.look = null;
	}
	remember(path);
	layout.activeSequence = path;
}

/** Open a sequence in a Video Sequencer of this workspace, or one opened as Preferences says
    (docs/editors/window/editor-types.md#opening-editors). */
export async function openSequence(path: string): Promise<void> {
	const target = await editorArea('sequencer');
	if (target) showSequence(target, path);
}

/** The Video Sequencers showing a sequence, in every workspace, by their state. */
export function sequencersShowing(path: string): SequencerSpace[] {
	return layout.workspaces.flatMap(shownAreas).flatMap((a) => {
		const s = a.spaces.sequencer as SequencerSpace | undefined;
		return s?.path === path ? [s] : [];
	});
}

/** Strips selected in every Video Sequencer showing their sequence, one of them active, as a
    Timeline's overview selects one (docs/editors/timeline.md#the-body). */
export function selectInSequencers(path: string, ids: string[], active: string): void {
	for (const s of sequencersShowing(path)) {
		s.selected = ids;
		s.active = active;
		s.transition = null;
	}
}

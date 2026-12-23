/* What a Timeline shows (docs/editors/timeline.md#what-it-shows): the area's state, and which
   sequence: the one the Video Sequencer used last shows (`layout.activeSequence`), as Blender's
   Timeline shows the window's scene, unless the area keeps its own (the pin). */

import { layout, space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import type { Units } from './time-units.ts';

export interface TimelineSpace extends Record<string, unknown> {
	/** Keep `path` here rather than follow the Video Sequencer used last (Blender's pin). */
	pinned: boolean;
	/** The sequence shown last, the engine's full path: the pinned one, or the last followed. */
	path: string | null;
	/** The frame played to, from 0, and Mute Sound, kept for the sequence's clock. */
	frame: number;
	muted: boolean;
	/** Pixels a frame, at Resolution Scale 1, and the frame at the left edge. */
	zoom: number;
	scroll: number;
	units: Units;
	snap: boolean;
	/** The markers selected, and the active one, whose fields the sidebar shows. */
	selected: string[];
	active: string | null;
	sidebar: boolean;
	tab: string;
}

export function timelineSpace(area: AreaLeaf): TimelineSpace {
	return areaSpace<TimelineSpace>(area, 'timeline', () => ({
		pinned: false, path: null, frame: 0, muted: false, zoom: 4, scroll: -5, units: 'frames', snap: true,
		selected: [], active: null, sidebar: false, tab: 'marker'
	}));
}

/** The sequence a Timeline shows: its own when pinned, else the active one, else the last it showed. */
export function timelineShown(s: TimelineSpace): string | null {
	return s.pinned ? s.path : (layout.activeSequence ?? s.path);
}

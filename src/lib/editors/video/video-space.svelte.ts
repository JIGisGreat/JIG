/* What a Media Player shows (docs/editors/video-player.md): the area's state (a file, or Media
   and where it came from; Follow Previews; the view and its transform; where it's played to and
   how; In and Out), the media opened this session, the latest runs' Media results from the log,
   what a file holds (Media Info), and opening media in a Media Player as Preferences › Open
   Editors says. */

import { engine, engineCall } from '#lib/app/engine.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { opensContent } from '#lib/app/editor-sockets.ts';
import { space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { isMediaValue, lastMediaPreview, mediaName } from '#lib/graph/media.svelte.ts';
import type { Channel } from '#lib/colour/gl-picture.ts';
import { VIEW_DEFAULTS, type View } from '#lib/colour/view-transform.ts';

/** The kinds of file a Media Player opens, by extension: what FFmpeg reads that's video or
    sound. The engine says when one isn't. */
export const MEDIA_EXTENSIONS = [
	'.mp4', '.m4v', '.mov', '.mkv', '.webm', '.avi', '.mpg', '.mpeg', '.ts', '.mts', '.m2ts', '.wmv', '.flv', '.ogv', '.3gp', '.gif',
	'.mp3', '.m4a', '.aac', '.wav', '.flac', '.ogg', '.opus', '.wma', '.aif', '.aiff'
];

/** A clip dragged from a Media Player (`clip-marks.ts`): its In and Out as a `ClipTrim`, beside
    its path as a file's. */
export const CLIP_DRAG_TYPE = 'application/x-jig-clip';

/** Whether a file is video or sound a Media Player opens, by its extension. */
export const isMediaPath = (path: string): boolean => MEDIA_EXTENSIONS.some((x) => path.toLowerCase().endsWith(x));

/** Where Media came from, for its name and the sidebar. */
export interface MediaFrom {
	name: string;
	workflow?: string;
	output?: string;
	node?: string;
}

/** Display Channels for video, which has no alpha: Blender's Movie Clip Editor's R, G and B. */
export type VideoChannels = Extract<Channel, 'colour' | 'r' | 'g' | 'b'>;

export interface VideoSpace extends Record<string, unknown> {
	/** A file shown, the engine's full path. */
	path: string | null;
	/** Media shown instead, a recipe: a run's result. */
	media: unknown;
	from: MediaFrom | null;
	/** Shows the Media a Preview showed last instead (`lastMediaPreview`). */
	follow: boolean;
	/** The view: null zoom is Home's, worked out for the area's size. */
	zoom: number | null;
	x: number;
	y: number;
	channels: VideoChannels;
	view: View;
	exposure: number;
	gamma: number;
	/** Where it's played to, in seconds, kept when it stops or is moved. */
	time: number;
	volume: number;
	muted: boolean;
	speed: number;
	loop: boolean;
	/** In and Out (I and O), frames from 0, Out's included, or null at the clip's edges. */
	mark_in: number | null;
	mark_out: number | null;
	/** The proxy's size in percent: 25, 50, 75 or 100, or 0 for the smallest at least 640 wide. */
	proxy: number;
	sidebar: boolean;
	tab: string;
}

export function videoSpace(area: AreaLeaf): VideoSpace {
	return areaSpace<VideoSpace>(area, 'video', () => ({
		path: null, media: null, from: null, follow: false, zoom: null, x: 0, y: 0, channels: 'colour', ...VIEW_DEFAULTS,
		time: 0, volume: 1, muted: false, speed: 1, loop: true, mark_in: null, mark_out: null, proxy: 0, sidebar: false, tab: 'footage'
	}));
}

export interface Shown {
	/** What the engine is asked to play: a file's path or a recipe. */
	value: unknown;
	path: string | null;
	from: MediaFrom | null;
}

/** What the area shows now: a Preview's Media while it follows them. */
export function shownIn(s: VideoSpace): Shown {
	if (s.follow) {
		const p = lastMediaPreview;
		return { value: p.value, path: null, from: p.value ? { name: mediaName(p.value), workflow: p.workflow, node: p.node } : null };
	}
	return { value: s.path ?? s.media ?? null, path: s.path, from: s.from };
}

// ── Opened this session ──────────────────────────────────────────────────────

export interface Opened {
	path: string | null;
	media: unknown;
	from: MediaFrom | null;
}

/** The media opened this session, newest first: the header's browser. */
export const opened = $state<{ list: Opened[] }>({ list: [] });

const keyOf = (o: { path: string | null; media: unknown }) => o.path ?? JSON.stringify(o.media ?? null);

export function remember(o: Opened): void {
	if (!o.path && !o.media) return;
	opened.list = [o, ...opened.list.filter((x) => keyOf(x) !== keyOf(o))].slice(0, 20);
}

/** Whether the area shows this, as it is, not by following a Preview. */
export const showing = (s: VideoSpace, o: { path: string | null; media: unknown }): boolean => !s.follow && keyOf(s) === keyOf(o);

/** Show a file or Media in an area, from its start, Home's view. */
export function showMedia(area: AreaLeaf, o: Opened): void {
	mediaIn(videoSpace(area), o);
}

function mediaIn(s: VideoSpace, o: Opened): void {
	if (!showing(s, o)) {
		s.follow = false;
		s.zoom = null;
		s.time = 0;
		s.mark_in = s.mark_out = null;
		s.path = o.path;
		s.media = o.path ? null : o.media;
	}
	s.from = o.from;
	remember(o);
}

/** A file's path or Media as Open shows it, from where it's named. */
const opening = (value: unknown, from: MediaFrom | null): Opened => {
	const path = typeof value === 'string' ? value : null;
	return { path, media: path ? null : value, from: from ?? { name: mediaName(value) } };
};

// What a dashboard's wire gives a Media Player (docs/editors/dashboard/placements.md#area-widgets).
opensContent('video', 'media', (s, v) => mediaIn(s as VideoSpace, opening(v, null)));

/** Open a file's path or Media in a Media Player of this workspace, or one opened as Preferences
    says (docs/editors/window/editor-types.md#opening-editors). */
export async function openVideo(value: unknown, from: MediaFrom | null = null): Promise<void> {
	const target = await editorArea('video');
	if (!target) return;
	showMedia(target, opening(value, from));
}

// ── Playing it ───────────────────────────────────────────────────────────────

/** Media Info's answer, for a file: the sidebar's Footage. */
export interface MediaInfo {
	duration: number;
	width: number;
	height: number;
	frame_rate: number;
	frames: number;
	video_codec: string;
	audio_codec: string;
	sample_rate: number;
	channels: number;
	bit_rate: number;
}

export const describeFile = (path: string) =>
	engineCall<MediaInfo>('GET', `/api/media/info?path=${encodeURIComponent(path)}`, undefined, { quiet: true });

// ── Run results ──────────────────────────────────────────────────────────────

export interface Result {
	media: unknown;
	from: MediaFrom;
}

/** The Media in the latest runs' results in the log, newest first, `max` of them. */
export function runResults(max = 12): Result[] {
	const found: Result[] = [];
	const seen = new Set<string>();
	const log = engine.log;
	for (let i = log.length - 1; i >= 0 && found.length < max; i--) {
		const e = log[i];
		if (e.level !== 'result' || !e.outputs) continue;
		const workflow = e.workflow?.name ?? '';
		for (const o of e.outputs) {
			if (found.length >= max || (o.type !== 'media' && !isMediaValue(o.value)) || !o.value) continue;
			const key = JSON.stringify(o.value);
			if (seen.has(key)) continue;
			seen.add(key);
			found.push({ media: o.value, from: { name: o.name, workflow, output: o.name } });
		}
	}
	return found;
}

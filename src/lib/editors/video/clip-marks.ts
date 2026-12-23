/* The Media Player's In and Out (docs/editors/video-player.md#in-and-out), as a source monitor's
   in Premiere or Resolve: I and O mark the frame shown, Shift+I and Shift+O go to them, Alt+X
   clears both; the clip, a file's, dragged from the transport onto a Video Sequencer's channels
   (`CLIP_DRAG_TYPE`), or added with Clip › Add to Sequence at the playhead of the sequence the
   Video Sequencer used last, makes strips trimmed to them. The menus' items and the keys, built
   from what the player gives them, as `video-menus.ts`'s are. */

import { layout } from '#lib/app/layout.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { dragLabel } from '#lib/utils/drag_image.ts';
import { baseName, FILE_DRAG_TYPE } from '../files/files.svelte.ts';
import { NODE_DRAG_TYPE } from '#lib/graph/editor.svelte.ts';
import { openFor } from '../sequencer/open-sequence.svelte.ts';
import { addStrips } from '../sequencer/sequence-edits.ts';
import type { Viewer } from './video-menus.ts';
import { CLIP_DRAG_TYPE, type VideoSpace } from './video-space.svelte.ts';
import { trimOf } from './video-time.ts';

/** In or Out at a frame: an Out before a new In, or an In after a new Out, cleared. */
export function mark(space: VideoSpace, which: 'in' | 'out', frame: number): void {
	if (which === 'in') {
		space.mark_in = frame;
		if (space.mark_out !== null && space.mark_out < frame) space.mark_out = null;
	} else {
		space.mark_out = frame;
		if (space.mark_in !== null && space.mark_in > frame) space.mark_in = null;
	}
}

const setIn = (v: Viewer) => mark(v.space, 'in', v.player.frame);
const setOut = (v: Viewer) => mark(v.space, 'out', v.player.frame);

export function clearMarks(v: Viewer): void {
	v.space.mark_in = v.space.mark_out = null;
}

const trim = (v: Viewer) => trimOf(v.space.mark_in, v.space.mark_out, v.player.rate, v.player.frames);

/** The sequence a clip is added to: the Video Sequencer's used last, while an area shows it. */
const target = () => (layout.activeSequence ? openFor(layout.activeSequence) : undefined);

/** Clip › Add to Sequence: the file, trimmed to In and Out, at the sequence's playhead. */
export function addToSequence(v: Viewer): void {
	const path = v.shown.path;
	const into = target();
	if (!path) return;
	if (!into?.info) return void report('info', rpt('Show a sequence in a Video Sequencer to add the clip to it.'), {}, 3000);
	v.player.pause();
	void addStrips(into, [{ kind: 'file', source: path, channel: 1, trim: trim(v) }], into.player.frame);
}

/** The clip dragged: its file, for a File Browser or a node editor too, with its In and Out. */
export function dragClip(v: Viewer, e: DragEvent): void {
	const path = v.shown.path;
	if (!path || !e.dataTransfer) return void e.preventDefault();
	e.dataTransfer.setData(FILE_DRAG_TYPE, JSON.stringify([path]));
	e.dataTransfer.setData(CLIP_DRAG_TYPE, JSON.stringify(trim(v)));
	e.dataTransfer.setData(NODE_DRAG_TYPE, `file:${path}`);
	e.dataTransfer.setData('text/plain', path);
	e.dataTransfer.effectAllowed = 'copy';
	dragLabel(e, baseName(path));
}

/** Clip's items for In and Out and adding the clip. */
export function markItems(v: Viewer): MenuButtonItem[] {
	const none = !v.shown.value;
	const { mark_in, mark_out } = v.space;
	const into = target();
	return [
		{ id: 'in', label: t('Set In'), icon: 'lucide:arrow-right-from-line', separator: true, keys: t('I', null, 'key'), disabled: none, onclick: () => setIn(v) },
		{ id: 'out', label: t('Set Out'), icon: 'lucide:arrow-right-to-line', keys: t('O', null, 'key'), disabled: none, onclick: () => setOut(v) },
		{ id: 'clear', label: t('Clear In and Out'), keys: t('Alt+X', null, 'key'), disabled: mark_in === null && mark_out === null, onclick: () => clearMarks(v) },
		{
			id: 'add', label: t('Add to Sequence'), icon: 'lucide:film', separator: true, disabled: !v.shown.path || !into?.info,
			description: into?.info ? tip('Add it from In to Out at {sequence}’s playhead', { sequence: into.info.name }) : tip('Show a sequence in a Video Sequencer to add the clip to it'),
			onclick: () => addToSequence(v)
		}
	];
}

/** Playback's items going to In and Out. */
export function goItems(v: Viewer): MenuButtonItem[] {
	const { mark_in, mark_out } = v.space;
	return [
		{ id: 'to-in', label: t('Jump to In'), separator: true, keys: t('Shift+I', null, 'key'), disabled: mark_in === null, onclick: () => mark_in !== null && v.player.toFrame(mark_in) },
		{ id: 'to-out', label: t('Jump to Out'), keys: t('Shift+O', null, 'key'), disabled: mark_out === null, onclick: () => mark_out !== null && v.player.toFrame(mark_out) }
	];
}

/** I, O, Shift+I, Shift+O and Alt+X over the area; whether it was one. */
export function markKey(v: Viewer, e: KeyboardEvent): boolean {
	if (e.ctrlKey || e.metaKey || !v.shown.value) return false;
	const key = e.key.toLowerCase();
	const { mark_in, mark_out } = v.space;
	if (e.altKey) {
		if (key !== 'x' || e.shiftKey) return false;
		clearMarks(v);
	} else if (key === 'i' && !e.shiftKey) setIn(v);
	else if (key === 'o' && !e.shiftKey) setOut(v);
	else if (key === 'i' && mark_in !== null) v.player.toFrame(mark_in);
	else if (key === 'o' && mark_out !== null) v.player.toFrame(mark_out);
	else return false;
	return true;
}

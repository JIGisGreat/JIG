/* Menu items the Timeline and the Video Sequencer share (docs/editors/timeline.md#menus-and-keys):
   the units their rulers count in, and markers added and gone to, as Blender's View and Marker
   menus have them in both. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { addMarker, type Editable } from '../sequencer/sequence-edits.ts';
import type { SequencePlayer } from '../sequencer/sequence-player.svelte.ts';
import type { Units } from './time-units.ts';

/** Frames, Seconds (Ctrl+T, as Blender's Show Seconds) or Steps, as radio items. */
export function unitItems(space: { units: Units }): MenuButtonItem[] {
	const all: { value: Units; label: string; keys?: string; description?: string }[] = [
		{ value: 'frames', label: t('Frames', null, 'video') },
		{ value: 'seconds', label: t('Seconds'), keys: t('Ctrl+T', null, 'key') },
		{ value: 'steps', label: t('Steps'), description: tip('Beats at the sequence’s Tempo, each of Steps per Beat; moves, trims and the playhead snap to them') }
	];
	return all.map((u, i) => ({ id: `units-${u.value}`, label: u.label, keys: u.keys, description: u.description, separator: i === 0, checked: space.units === u.value, onclick: () => (space.units = u.value) }));
}

/** Ctrl+T: seconds, or back to frames. */
export const toggleSeconds = (space: { units: Units }) => (space.units = space.units === 'seconds' ? 'frames' : 'seconds');

/** The marker frames before or after the playhead, as Blender's Jump to Next and Previous Marker. */
export function jumpToMarker(sq: Editable, player: SequencePlayer, dir: 1 | -1): void {
	const frames = [...new Set((sq.info?.markers ?? []).map((m) => m.frame))].sort((a, b) => a - b);
	player.jump(frames, dir);
}

/** Add Marker and the jumps between them. */
export function markerAdding(sq: Editable, player: SequencePlayer): MenuButtonItem[] {
	const none = !sq.info;
	const any = !!sq.info?.markers.length;
	return [
		{ id: 'add-marker', label: t('Add Marker'), icon: 'lucide:bookmark-plus', keys: t('M', null, 'key'), disabled: none, onclick: () => void addMarker(sq, player.frame) },
		{ id: 'prev-marker', label: t('Jump to Previous Marker'), separator: true, disabled: !any, onclick: () => jumpToMarker(sq, player, -1) },
		{ id: 'next-marker', label: t('Jump to Next Marker'), disabled: !any, onclick: () => jumpToMarker(sq, player, 1) }
	];
}

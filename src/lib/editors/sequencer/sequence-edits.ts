/* The Video Sequencer's and the Timeline's edits (docs/editors/sequencer.md#editing, timeline.md):
   each through the operation its node runs (`/api/sequences/…`, docs/nodes/sequences.md), and each an undo step. The file is
   kept from before an edit and after it, and undoing writes the one before back, so ids and what
   other editors wrote come back exactly, and redoing the one after; each only while the file is
   as the step left it, or the step is refused (`files/file-steps.ts`). One edit to a file at a
   time, in the order made, as the Spreadsheet's are. */

import { engineCallOrThrow, report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { fileStep } from '../files/file-steps.ts';
import { baseName } from '../files/files.svelte.ts';
import { openFor } from './open-sequence.svelte.ts';
import type { Sequencer } from './sequencer.svelte.ts';
import { selectInSequencers } from './sequencer-space.svelte.ts';
import { trimFrames, type SequenceInfo } from './strips.ts';

/** What an edit is made to: a Video Sequencer's or a Timeline's sequence shown. */
export interface Editable {
	readonly path: string | null;
	readonly info: SequenceInfo | null;
}

const queues = new Map<string, Promise<unknown>>();

function inTurn<T>(path: string, job: () => Promise<T>): Promise<T> {
	const done = (queues.get(path) ?? Promise.resolve()).catch(() => {}).then(job);
	queues.set(path, done);
	return done;
}

type Send = (path: string) => Promise<SequenceInfo>;

/** Make an edit to the sequence shown, `send` its request, as an undo step named `name`. `deletes`
    is for one that deleted something (its sound). Gives the sequence as it is after, or null
    when it was refused, which is said. */
export function edit(sq: Editable, name: string, send: Send, deletes = false): Promise<SequenceInfo | null> {
	const path = sq.path;
	if (!path) return Promise.resolve(null);
	const into = history.into;
	// Shown in every area showing the file, whichever made it.
	const shown = (info: SequenceInfo) => openFor(path)?.put(info);
	return inTurn(path, async () => {
		const step = await fileStep(path, () => send(path), (job) => inTurn(path, job));
		const info = step.made;
		shown(info);
		const load = () => openFor(path)?.load();
		history.push(
			{
				name,
				undo: async () => {
					await step.undo();
					await load();
				},
				redo: async () => {
					await step.redo();
					await load();
				},
				where: () => baseName(path),
				size: step.size,
				deletes
			},
			into
		);
		return info;
	}).catch((e: unknown) => {
		report('error', rpt("Couldn't change {name}: {error}", { name: baseName(path), error: message(e) }));
		return null;
	});
}

const call = (method: string, url: string, body: Record<string, unknown>): Send =>
	(path) => engineCallOrThrow<SequenceInfo>(method, url, { path, ...body }) as Promise<SequenceInfo>;

// ── Strips ───────────────────────────────────────────────────────────────────

export interface Adding {
	kind: 'file' | 'sound' | 'colour';
	source?: string;
	colour?: string;
	channel?: number;
	length?: number;
	/** A clip's In and Out, seconds into the file (the Media Player's). */
	trim?: { from?: number; to?: number };
}

/** Add strips, one after another from `frame`, each in `channel` or the lowest above with room,
    as one step; the strips added are selected in every Video Sequencer showing the sequence. */
export async function addStrips(sq: Editable, adding: Adding[], frame: number): Promise<void> {
	if (!adding.length) return;
	// Each starts where the one before ended, worked out as it's sent, so a redo does the same.
	const ends: number[] = [];
	const added: string[] = [];
	const name = adding.length > 1 ? t('Add Strips') : t('Add Strip');
	await history.together(name, () => Promise.all(adding.map((a, i) =>
		edit(sq, name, async (path) => {
			const at = i === 0 ? frame : ends[i - 1];
			const { trim, ...given } = a;
			const cut = trim ? trimFrames(trim, sq.info?.frame_rate || 24) : {};
			const info = await call('POST', '/api/sequences/strips', { channel: 1, ...given, ...cut, frame: at })(path);
			const mine = info.strips.filter((s) => info.added?.includes(s.id));
			ends[i] = Math.max(at, ...mine.map((s) => s.end));
			added.push(...mine.map((s) => s.id));
			return info;
		})
	)));
	if (added.length && sq.path) selectInSequencers(sq.path, added, added[added.length - 1]);
}

/** Move strips (and those linked) by frames and channels, as G does. */
export const moveStrips = (sq: Sequencer, ids: string[], frames: number, channels: number) =>
	edit(sq, t('Move'), call('PATCH', '/api/sequences/strips', { strips: ids, move: frames, channels }));

/** Set strips' fields: a trim's Start, Length and Offset, a Name, Mute, Volume, Colour, Linked. */
export const changeStrips = (sq: Sequencer, name: string, ids: string[], changes: Record<string, unknown>) =>
	edit(sq, name, call('PATCH', '/api/sequences/strips', { strips: ids, changes }));

/** Cut strips at a frame, as K does: those named, or every strip there when none is. */
export async function splitStrips(sq: Sequencer, ids: string[], frame: number): Promise<void> {
	const crossed = (sq.info?.strips ?? []).filter((s) => (!ids.length || ids.includes(s.id)) && s.start < frame && frame < s.end);
	if (!crossed.length) {
		report('info', rpt('No strip there crosses the playhead.'), {}, 3000);
		return;
	}
	await edit(sq, t('Split'), call('POST', '/api/sequences/strips/split', { strips: ids, frame }));
}

export async function removeStrips(sq: Sequencer, ids: string[]): Promise<void> {
	if (ids.length) await edit(sq, t('Delete Strips'), call('POST', '/api/sequences/strips/remove', { ids }), true);
}

// ── Cross-dissolves and the sequence ─────────────────────────────────────────

/** A cross-dissolve at the cut between two strips, `length` frames centred on it. */
export const addTransition = (sq: Sequencer, a: string, b: string, length: number) =>
	edit(sq, t('Add Cross-dissolve'), call('POST', '/api/sequences/transitions', { strips: [a, b], length }));

/** Change cross-dissolves' Length (centred on the cut), Before and After. */
export const changeTransitions = (sq: Sequencer, ids: string[], changes: Record<string, number>) =>
	edit(sq, t('Change Cross-dissolve'), call('PATCH', '/api/sequences/transitions', { transitions: ids, changes }));

export async function removeTransitions(sq: Sequencer, ids: string[]): Promise<void> {
	if (ids.length) await edit(sq, t('Remove Cross-dissolves'), call('POST', '/api/sequences/transitions/remove', { ids }), true);
}

/** Change Sequence: its name, frame rate, size, range, Tempo and Steps per Beat. */
export const changeSequence = (sq: Editable, changes: Record<string, unknown>) =>
	edit(sq, t('Change Sequence'), call('PATCH', '/api/sequences', { changes }));

// ── Markers ──────────────────────────────────────────────────────────────────

/** M: a marker at a frame, named as Blender names one; gives its id. */
export async function addMarker(sq: Editable, frame: number, colour = 'red'): Promise<string | null> {
	let made: string | null = null;
	await edit(sq, t('Add Marker'), async (path) => {
		const got = await engineCallOrThrow<SequenceInfo & { marker: string }>('POST', '/api/sequences/markers', { path, frame, colour });
		made = got.marker;
		return got;
	});
	return made;
}

/** Move markers by frames, as G does. */
export const moveMarkers = (sq: Editable, ids: string[], frames: number) =>
	edit(sq, t('Move Markers'), call('PATCH', '/api/sequences/markers', { markers: ids, move: frames }));

/** Set markers' Name, Frame or Colour. */
export const changeMarkers = (sq: Editable, name: string, ids: string[], changes: Record<string, unknown>) =>
	edit(sq, name, call('PATCH', '/api/sequences/markers', { markers: ids, changes }));

export async function removeMarkers(sq: Editable, ids: string[]): Promise<void> {
	if (ids.length) await edit(sq, t('Delete Markers'), call('POST', '/api/sequences/markers/remove', { ids }), true);
}

/** New Sequence: an empty `.otio` file in a folder, given back for opening. Making a file isn't
    an undo step, as saving one isn't. */
export async function newSequence(folder: string, file: string, frame_rate = 24): Promise<string | null> {
	try {
		const made = await engineCallOrThrow<SequenceInfo>('POST', '/api/sequences', { folder, file, frame_rate });
		return made?.path ?? null;
	} catch (e) {
		report('error', rpt("Couldn't make {name}: {error}", { name: file, error: message(e) }));
		return null;
	}
}

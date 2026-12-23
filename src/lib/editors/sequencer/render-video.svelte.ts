/* Sequence › Render Video… (docs/editors/sequencer.md#rendering-a-video): the sequence made a
   video file by a run of Essentials' Render Sequence, its Group Inputs the dialog's values, so
   the render has a run's progress, Stop and outcome. The dialog's choices are the group's own
   (its inputs' defaults and menus, from the engine), and what was chosen is kept per sequence in
   the area (`renders`). */

import { socketProtocols } from '#lib/app/account/session-key.ts';
import { engineCall } from '#lib/app/engine.svelte.ts';
import { missingText, type Missing } from '#lib/app/errors.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { toast, type ToastAction } from '#lib/state/toast.svelte.ts';
import { issueText, toastDone, type RunEvent } from '#lib/graph/run-events.ts';
import type { Issue } from '#lib/graph/types.ts';
import { baseName, canShowInFileBrowser, parent, showInFileBrowser } from '../files/files.svelte.ts';
import { SEQUENCE_EXTENSION, type SequencerSpace } from './sequencer-space.svelte.ts';

/** Essentials' Render Sequence (docs/nodes/sequences.md#render-sequence). */
export const RENDER_SEQUENCE = 'lib@essentials:default-render-sequence:root';

/** What the dialog sets: Render Sequence's inputs by id, but the sequence. */
export interface RenderSettings {
	folder: string;
	file: string;
	container: string;
	if_exists: string;
	quality: number;
	speed: string;
	hardware: string;
	video_codec: string;
	audio_codec: string;
	extra: string;
}

export interface MenuOption {
	value: string;
	label: string;
}

/** Render Sequence as the engine describes it: its inputs and their menus. */
export interface RenderTarget extends Missing {
	name: string;
	inputs: { id: string; name: string; default: unknown }[];
	hints: Record<string, { options?: MenuOption[]; min?: number; max?: number }>;
}

let target: Promise<RenderTarget | null> | null = null;

/** Render Sequence's inputs, asked of the engine once a session (again after a failure). */
export function renderTarget(): Promise<RenderTarget | null> {
	target ??= engineCall<RenderTarget>('GET', `/api/targets/${encodeURIComponent(RENDER_SEQUENCE)}`).then((got) => {
		if (!got || got.missing) target = null;
		return got;
	});
	return target;
}

/** Which Video Sequencer's dialog is open, by its area's id. */
export const renderAsk = $state<{ area: string | null }>({ area: null });

/** The sequence's settings: those chosen last for it in this area, else the group's defaults
    with the video beside the sequence, named after it. */
export function settingsFor(space: SequencerSpace, path: string, got: RenderTarget): RenderSettings {
	const defaults = Object.fromEntries(got.inputs.filter((i) => i.id !== 'sequence').map((i) => [i.id, i.default])) as Partial<RenderSettings>;
	const name = baseName(path);
	const stem = name.toLowerCase().endsWith(SEQUENCE_EXTENSION) ? name.slice(0, -SEQUENCE_EXTENSION.length) : name;
	const fresh: RenderSettings = {
		container: 'mp4', if_exists: 'number', quality: 55, speed: 'good', hardware: 'auto', video_codec: 'auto', audio_codec: 'auto', extra: '',
		...defaults,
		folder: parent(path) ?? '',
		file: stem
	};
	return current({ ...fresh, ...(space.renders?.[path] ?? {}) }, got);
}

/** Only the settings the group still has an input for: what was kept for a sequence may name
    one an edit has since removed, which the run would refuse. */
function current(s: RenderSettings, got: RenderTarget): RenderSettings {
	const ids = new Set(got.inputs.filter((i) => i.id !== 'sequence').map((i) => i.id));
	return Object.fromEntries(Object.entries(s).filter(([k]) => ids.has(k))) as unknown as RenderSettings;
}

/** The most sequences an area remembers settings for, the last rendered kept. */
const KEPT = 20;

/** Keep what was chosen for a sequence, and render it. */
export async function renderVideo(space: SequencerSpace, path: string, settings: RenderSettings, got: RenderTarget): Promise<boolean> {
	const s = current(settings, got);
	const kept = Object.entries(space.renders ?? {}).filter(([p]) => p !== path).slice(-(KEPT - 1));
	space.renders = Object.fromEntries([...kept, [path, { ...s }]]);
	const res = await engineCall<{ ok: boolean; run?: string; issues: Issue[] }>('POST', '/api/run', { key: RENDER_SEQUENCE, inputs: { ...s, sequence: path } });
	if (!res) return false;
	const name = baseName(path);
	if (!res.ok || !res.run) {
		const errors = res.issues.filter((i) => i.severity === 'error').map(issueText).join('; ');
		toast.error(rpt('“{name}” can’t be rendered: {errors}', { name, errors }), 8000);
		return false;
	}
	toast.info(rpt('Rendering “{name}”…', { name }), 3000);
	follow(res.run, name);
	return true;
}

/** Follow the run to its end: the video's path from its results, then a toast to open or show
    it, or the run's failure as any run's is said. */
function follow(run: string, name: string): void {
	const proto = location.protocol === 'https:' ? 'wss' : 'ws';
	const ws = new WebSocket(`${proto}://${location.host}/api/runs/${run}`, socketProtocols());
	let saved = '';
	let done = false;
	ws.onmessage = (m) => {
		const e = JSON.parse(m.data) as RunEvent;
		if (e.type === 'result') saved = String(e.outputs.path ?? '');
		else if (e.type === 'done') {
			done = true;
			ws.close();
			if (e.status === 'succeeded' && saved) rendered(saved);
			else toastDone(name, e);
		}
	};
	ws.onclose = () => {
		if (!done) toast.error(rpt('Lost connection to the engine while rendering “{name}”', { name }), 8000);
	};
}

/** The video made: open it in a Media Player, or show it in a File Browser. */
function rendered(path: string): void {
	const actions: ToastAction[] = [
		{ label: t('Open in Media Player'), onclick: () => void import('../video/video-space.svelte.ts').then((m) => m.openVideo(path)) }
	];
	if (canShowInFileBrowser()) actions.push({ label: t('Show in File Browser'), onclick: () => void showInFileBrowser(path, false) });
	toast.success(rpt('Rendered “{name}”', { name: baseName(path) }), 15000, actions);
}

export const optionsOf = (got: RenderTarget | null, id: string): MenuOption[] => got?.hints[id]?.options ?? [];

export const missing = (got: RenderTarget | null): string => (got ? missingText(got) : '');

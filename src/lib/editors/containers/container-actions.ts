/* What the Containers editor does to containers, images, networks and volumes
   (docs/editors/containers/managing.md#actions), each through its operation's endpoint. What can be
   put back is an undo step whose reverse is the opposite action (started and stopped, paused and
   resumed, renamed, connected and disconnected, a network made); what can't (removing, pruning,
   pulling, killing) isn't one. What deletes data is refused with 409 `confirm` until it's asked
   about: `ask` puts the question, and it's sent again confirmed. */

import { engineCallOrThrow, report } from '#lib/app/engine.svelte.ts';
import { ApiError, engineText, message, type EngineMessage } from '#lib/app/errors.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';

/** What the confirm dialog asks: resolved true once it's confirmed. */
export interface Question {
	title: string;
	description: string;
	label: string;
}
export type Ask = (q: Question) => Promise<boolean>;

const path = (...parts: string[]) => '/api/containers/' + parts.map(encodeURIComponent).join('/');

/** A request, its refusal reported; on 409 `confirm`, asked and sent again with `confirm`
    (in the query of a DELETE, the body otherwise). Null when it failed or wasn't confirmed. */
async function send<T>(method: string, url: string, body?: Record<string, unknown>, ask?: Ask, q?: Question): Promise<T | null> {
	try {
		return await engineCallOrThrow<T>(method, url, body);
	} catch (e) {
		if (e instanceof ApiError && e.code === 'confirm' && ask && q) {
			if (!(await ask({ ...q, description: q.description || e.message }))) return null;
			const again = method === 'DELETE' ? `${url}${url.includes('?') ? '&' : '?'}confirm=true` : url;
			return send<T>(method, again, method === 'DELETE' ? body : { ...body, confirm: true });
		}
		report('error', message(e));
		return null;
	}
}

// ── Containers ─────────────────────────────────────────────────────────────

export type Action = 'start' | 'stop' | 'restart' | 'pause' | 'resume' | 'kill';

const REVERSE: Partial<Record<Action, Action>> = { start: 'stop', stop: 'start', pause: 'resume', resume: 'pause' };

const STEP: Record<Action, () => string> = {
	start: () => t('Start Container'),
	stop: () => t('Stop Container'),
	restart: () => t('Restart Container'),
	pause: () => t('Pause Container'),
	resume: () => t('Resume Container'),
	kill: () => t('Kill Container')
};

interface Acted {
	id: string;
	name: string;
	changed: boolean;
}

const acting = (id: string, action: Action) => send<Acted>('POST', path('containers', id, action));

/** Act on a container; what can be put back is an undo step. */
export async function act(id: string, action: Action): Promise<boolean> {
	const got = await acting(id, action);
	const back = REVERSE[action];
	if (got?.changed && back) history.push({ name: STEP[action](), undo: () => void acting(id, back), redo: () => void acting(id, action) });
	return !!got;
}

const renaming = (id: string, name: string) => send<Acted & { was: string }>('POST', path('containers', id, 'rename'), { name });

export async function renameContainer(id: string, name: string): Promise<boolean> {
	const got = await renaming(id, name);
	if (got) history.push({ name: t('Rename Container'), undo: () => void renaming(id, got.was), redo: () => void renaming(id, got.name) });
	return !!got;
}

/** Remove a container: `force` stops it first, `volumes` deletes its anonymous volumes, which
    the dialog that asked about it confirmed. Not an undo step: what it ran is gone. */
export async function removeContainer(id: string, force: boolean, volumes: boolean): Promise<boolean> {
	const query = new URLSearchParams({ force: String(force), volumes: String(volumes), confirm: String(volumes) });
	return !!(await send('DELETE', `${path('containers', id)}?${query}`));
}

/** Add Container's short form (docs/editors/containers/managing.md#creating-one). */
export interface NewContainer {
	image: string;
	name: string;
	ports: string[];
	volumes: string[];
	environment: string[];
	restart: string;
	start: boolean;
}

interface Made {
	id: string;
	name: string;
	warnings: string[];
	started: boolean;
	/** Why it was made but not started, when Start was on: it's left made. */
	warning?: string;
	warning_said?: EngineMessage | null;
}

/** Add Container: what was made, a start Docker refused said as a warning (the engine's log
    has it already, so only the toast). */
export async function createContainer(form: NewContainer): Promise<Made | null> {
	const made = await send<Made>('POST', path('containers'), { ...form });
	if (made?.warning) toast.warning(engineText(made.warning, made.warning_said));
	return made;
}

/** Start or stop a Compose project's containers. */
export const actOnStack = (project: string, action: 'start' | 'stop') =>
	send<{ project: string; done: string[]; skipped?: string[] }>('POST', path('stacks', project, action));

// ── Images ─────────────────────────────────────────────────────────────────

export const pullImage = (image: string) => send<{ image: string }>('POST', path('pulls'), { image });
export const stopPull = (image: string) => send('POST', path('pulls', image, 'stop'));

export const removeImage = (image: string, force = false) => send('DELETE', `${path('images', image)}?force=${force}`);

export const pruneImages = (ask: Ask) =>
	send<{ deleted: string[]; reclaimed: number }>('POST', path('images', 'prune'), {}, ask, {
		title: t('Prune Images?'),
		description: t('Every dangling image, untagged and used by no container, is deleted. This can’t be undone.'),
		label: t('Prune')
	});

// ── Networks and volumes ───────────────────────────────────────────────────

const removingNetwork = (network: string) => send('DELETE', path('networks', network));
const creatingNetwork = (name: string, driver: string) => send<{ id: string; name: string }>('POST', path('networks'), { name, driver });

export async function createNetwork(name: string, driver: string): Promise<boolean> {
	const got = await creatingNetwork(name, driver);
	if (got) history.push({ name: t('New Network'), undo: () => void removingNetwork(got.name), redo: () => void creatingNetwork(name, driver) });
	return !!got;
}

/** Remove a network no container is on. Not an undo step: it'd come back with another id. */
export const removeNetwork = (network: string) => removingNetwork(network);

const joining = (network: string, container: string, connect: boolean) => send('POST', path('networks', network, connect ? 'connect' : 'disconnect'), { container });

export async function connectNetwork(network: string, container: string, connect: boolean): Promise<boolean> {
	const ok = !!(await joining(network, container, connect));
	const name = connect ? t('Connect to Network') : t('Disconnect from Network');
	if (ok) history.push({ name, undo: () => void joining(network, container, !connect), redo: () => void joining(network, container, connect) });
	return ok;
}

export const createVolume = (name: string, driver: string) => send<{ name: string }>('POST', path('volumes'), { name, driver });

export const removeVolume = (name: string, ask: Ask) =>
	send('DELETE', path('volumes', name), undefined, ask, {
		title: t('Remove Volume {name}?', { name }),
		description: t('The volume and the data in it are deleted. This can’t be undone.'),
		label: t('Remove')
	});

export const pruneVolumes = (every: boolean, ask: Ask) =>
	send<{ deleted: string[]; reclaimed: number }>('POST', path('volumes', 'prune'), { every }, ask, {
		title: t('Prune Volumes?'),
		description: every
			? t('Every volume no container uses is deleted, with its data. This can’t be undone.')
			: t('Every anonymous volume no container uses is deleted, with its data. This can’t be undone.'),
		label: t('Prune')
	});

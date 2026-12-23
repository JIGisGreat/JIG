/* Model profiles (docs/ai/models/nodes.md#model-profiles), as Preferences › AI › Model Profiles
   edits them and the Agents editor's Profile menu offers them: the engine's list, and making,
   changing and deleting them, each an undo step. */

import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { failure, message } from '#lib/app/errors.ts';
import { history } from '#lib/app/undo.svelte.ts';
import type { InputDescriptor } from '#lib/graph/types.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';

export interface ModelProfile {
	id: string;
	name: string;
	description: string;
	/** Model values; none is every model. */
	models: string[];
	/** Option ids, as Chat's and Agent's Options name them, to values. */
	options: Record<string, unknown>;
}

export type ProfileChanges = Partial<Pick<ModelProfile, 'name' | 'description' | 'models' | 'options'>>;

export const profiles = $state<{
	list: ModelProfile[];
	/** What a profile can set: the nodes' options as `/api/nodes` describes them. */
	options: InputDescriptor[];
	loaded: boolean;
	error: string | null;
	/** The one Preferences shows, by id, kept while the window is open. */
	shown: string;
}>({ list: [], options: [], loaded: false, error: null, shown: '' });

let loading: Promise<void> | null = null;

export function loadProfiles(): Promise<void> {
	loading ??= (async () => {
		try {
			const res = await fetch('/api/models/profiles');
			if (!res.ok) throw new Error((await failure(res)).message);
			const body = await res.json();
			profiles.list = body.profiles;
			profiles.options = body.options;
			profiles.error = null;
		} catch (e) {
			profiles.error = message(e);
		} finally {
			profiles.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

/** The profiles, loaded the first time they're asked for. Reactive. */
export function knownProfiles(): ModelProfile[] {
	if (!profiles.loaded && !loading) void loadProfiles();
	return profiles.list;
}

/** The ids of the profiles for a model value (empty for the default chat model), as the engine
    matches them, kept per value until the profiles or the defaults change. */
const forModel = $state<Record<string, string[]>>({});
const asking = new Set<string>();

export function profilesFor(model: string): ModelProfile[] | undefined {
	const key = model.trim();
	if (!(key in forModel) && !asking.has(key)) {
		asking.add(key);
		void fetch(`/api/models/profiles?model=${encodeURIComponent(key)}`)
			.then(async (res) => {
				if (!res.ok) return;
				const body = await res.json();
				forModel[key] = (body.profiles as (ModelProfile & { applies: boolean })[]).filter((p) => p.applies).map((p) => p.id);
			})
			.catch(() => undefined)
			.finally(() => asking.delete(key));
	}
	const ids = forModel[key];
	return ids && knownProfiles().filter((p) => ids.includes(p.id));
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T | null> {
	try {
		const res = await fetch(path, {
			method,
			headers: body ? { 'content-type': 'application/json', ...clientHeaders } : clientHeaders,
			...(body ? { body: JSON.stringify(body) } : {})
		});
		if (!res.ok) throw new Error((await failure(res)).message);
		return await res.json();
	} catch (e) {
		report('error', rpt("Couldn't change the model profile: {error}", { error: message(e) }));
		return null;
	}
}

const url = (id: string) => `/api/models/profiles/${encodeURIComponent(id)}`;

function put(p: ModelProfile): void {
	const i = profiles.list.findIndex((x) => x.id === p.id);
	const list = i < 0 ? [...profiles.list, p] : profiles.list.map((x) => (x.id === p.id ? p : x));
	profiles.list = list.sort((a, b) => a.name.localeCompare(b.name));
}

/** A new profile, shown; undoing deletes it. */
export async function createProfile(): Promise<ModelProfile | null> {
	const made = await send<ModelProfile>('POST', '/api/models/profiles', { name: newName('New Profile') });
	if (!made) return null;
	put(made);
	profiles.shown = made.id;
	history.push({
		name: t('New Model Profile'),
		undo: async () => void (await deleted(made.id)),
		redo: async () => void (await remade(made))
	});
	return made;
}

async function deleted(id: string): Promise<void> {
	if (await send('DELETE', url(id))) profiles.list = profiles.list.filter((p) => p.id !== id);
}

async function remade(p: ModelProfile): Promise<void> {
	const made = await send<ModelProfile>('POST', '/api/models/profiles', p);
	if (made) put(made);
}

/** Change its fields; undoing puts them back. */
export async function changeProfile(p: ModelProfile, changes: ProfileChanges, step = t('Change Model Profile')): Promise<void> {
	const into = history.into;
	const before = Object.fromEntries(Object.keys(changes).map((k) => [k, p[k as keyof ProfileChanges]]));
	const now = await send<ModelProfile>('PATCH', url(p.id), changes);
	if (!now) return;
	put(now);
	history.push({
		name: step,
		undo: async () => { const was = await send<ModelProfile>('PATCH', url(p.id), before); if (was) put(was); },
		redo: async () => { const again = await send<ModelProfile>('PATCH', url(p.id), changes); if (again) put(again); }
	}, into);
}

/** Delete it; undoing makes it again under its own id. */
export async function deleteProfile(p: ModelProfile): Promise<void> {
	await deleted(p.id);
	if (profiles.shown === p.id) profiles.shown = '';
	history.push({
		name: t('Delete Model Profile'),
		deletes: true,
		undo: async () => void (await remade(p)),
		redo: async () => void (await deleted(p.id))
	});
}

// Made, changed or deleted anywhere (a node, another window): read again. The defaults change
// which profiles are for an empty model.
onDataChange((c) => {
	if (!['model_profiles', 'connections', 'projects', '*'].includes(c.what)) return;
	for (const key of Object.keys(forModel)) delete forModel[key];
	if (c.what !== 'connections' && c.what !== 'projects') void loadProfiles();
});

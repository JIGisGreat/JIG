/* Every connection's models, as model pickers offer them, and the default of each kind
   (docs/ai/models/connections.md#the-model-value). Each kind's last list is kept for every picker
   of it, so a field can show a value's name with one request per kind, as is the connection each
   value is on; a change to the connections, the defaults or a key drops them, and they're fetched
   again when next wanted. */

import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';
import type { AutocompleteOption } from '#lib/components/Autocomplete.svelte';
import { inputValue, notUsedOn } from './sockets.ts';
import { message } from '#lib/app/errors.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { place } from '#lib/app/project.svelte.ts';

/** A kind of model as it's named in a sentence, "the default chat model". */
const KIND_NAMES: Record<string, () => string> = {
	chat: () => t('chat', null, 'model'),
	embedding: () => t('embedding', null, 'model'),
	vision: () => t('vision', null, 'model'),
	image: () => t('image', null, 'model'),
	speech: () => t('speech', null, 'model'),
	voice: () => t('voice', null, 'model'),
	text_encoder: () => t('text encoder', null, 'model'),
	vae: () => t('VAE', null, 'model')
};
export const kindName = (kind: string): string => KIND_NAMES[kind]?.() ?? kind;
import type { DefaultKind, GraphNodeData, ModelKind, ResolvedSocket } from './types.ts';

export interface ModelGroup {
	/** The connection's id, which a model value starts with. */
	connection: string;
	name: string;
	/** Its kind (`jig`, `ollama`, `anthropic`), and the kind's name (JIG, Ollama, Anthropic). */
	kind: string;
	label: string;
	models: { name: string; value: string; kinds: string[]; detail: string }[];
	/** Why its models couldn't be listed. */
	error?: string;
	/** Its models of this kind are files, which no model value names: JIG's image models. */
	files?: boolean;
}

/** What a model field says of models that are files (`ModelGroup.files`): the node that reads
    one, from the engine's `image_model` place, and, where the field's node can be swapped for
    it, the swap. */
export interface FilesNode {
	label: string;
	swap?: () => void;
}

export const models = $state<{
	groups: Partial<Record<string, ModelGroup[]>>;
	defaults: Record<string, string> | null;
	/** What an empty field uses, by kind, in the window's project: the default, or the engine's
	    own when there's none (`knownUses`). */
	uses: Record<string, string>;
	/** What an image loader's empty File loads, by its folder, in the window's project: `file`, or
	    `other`, the folder of a default image model that's for the other loader (`knownUses`). */
	files: Record<string, { file?: string; other?: string }>;
	/** The kinds the default image model needs set beside it: a diffusion model's text encoder
	    and VAE, as the engine works them out. */
	needs: DefaultKind[];
}>({
	groups: {},
	defaults: null,
	uses: {},
	files: {},
	needs: []
});

const pending = new Map<string, Promise<string | undefined>>();

/** A kind's models from every connection (`''` for every kind), asked afresh with `fresh`;
    returns why they couldn't be, if they couldn't. */
export async function fetchModels(kind: string, fresh = false): Promise<string | undefined> {
	try {
		const res = await fetch(`/api/models?kind=${encodeURIComponent(kind)}${fresh ? '&fresh=true' : ''}`);
		const body = await res.json();
		if (!res.ok) return typeof body.detail === 'string' ? body.detail : `engine responded ${res.status}`;
		models.groups[kind] = body.connections;
		models.defaults = body.defaults;
	} catch (e) {
		return e instanceof Error ? e.message : String(e);
	}
}

/** A kind's models as last fetched, fetching them once if they haven't been. Reactive. */
export function knownModels(kind: string): ModelGroup[] {
	const groups = models.groups[kind];
	if (!groups && !pending.has(kind)) {
		pending.set(kind, fetchModels(kind).finally(() => pending.delete(kind)));
	}
	return groups ?? [];
}

/** The default model value of each kind, fetched once. Reactive. */
export function knownDefaults(): Record<string, string> {
	if (!models.defaults && !pending.has('defaults')) {
		const p = fetch('/api/models/defaults')
			.then(async (res) => {
				if (!res.ok) return undefined;
				const body = await res.json();
				models.defaults = body.defaults;
				models.needs = body.needs ?? [];
				return undefined;
			})
			.catch(() => undefined)
			.finally(() => pending.delete('defaults'));
		pending.set('defaults', p);
	}
	return models.defaults ?? {};
}

/** Whether the defaults have been read, so a default that isn't set isn't taken for one that
    hasn't come yet. Reactive. */
export function defaultsRead(): boolean {
	knownDefaults();
	return models.defaults !== null;
}

/** The defaults once they've been fetched, for what needs them before it starts (dictation's
    speech model). */
export async function loadedDefaults(): Promise<Record<string, string>> {
	knownDefaults();
	await pending.get('defaults');
	return models.defaults ?? {};
}

// The project `models.uses` and `files` were last asked for: undefined to ask again.
let usesFor: string | null | undefined;

/** What an empty model field of each kind uses in the window's project, its own defaults over
    Preferences', asked again when the project changes. Reactive. */
export function knownUses(): Record<string, string> {
	const project = place.project ?? null;
	if (usesFor !== project && !pending.has('uses')) {
		usesFor = project;
		const p = fetch(`/api/models/defaults${project ? `?project=${encodeURIComponent(project)}` : ''}`)
			.then(async (res) => {
				if (!res.ok) return undefined;
				const body = await res.json();
				models.uses = body.uses;
				models.files = body.files ?? {};
				return undefined;
			})
			.catch(() => undefined)
			.finally(() => pending.delete('uses'));
		pending.set('uses', p);
	}
	return models.uses;
}

/** What an image loader's empty File loads, by its folder (`models.files`). Reactive. */
export function knownFiles(): Record<string, { file?: string; other?: string }> {
	knownUses();
	return models.files;
}

/** Ask for what empty fields use again, as it may have changed. */
function usesChanged(): void {
	if (usesFor === undefined) return;
	usesFor = undefined;
	knownUses();
}

export async function setDefaultModel(kind: DefaultKind, model: string): Promise<void> {
	try {
		const res = await fetch(`/api/models/defaults/${kind}`, {
			method: 'PUT',
			headers: { 'content-type': 'application/json', ...clientHeaders },
			body: JSON.stringify({ model })
		});
		const body = await res.json();
		if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `engine responded ${res.status}`);
		models.defaults = body.defaults;
		models.needs = body.needs ?? [];
		usesChanged();
	} catch (e) {
		report('error', rpt('Couldn\'t set the default {kind} model: {error}', { kind: kindName(kind), error: message(e) }));
	}
}

/** A model value's own name, without its connection's id when it has one: `qwen3:8b`. */
export function modelName(value: string, groups: ModelGroup[]): string {
	const at = value.indexOf(':');
	return at > 0 && groups.some((g) => g.connection === value.slice(0, at)) ? value.slice(at + 1) : value;
}

/** The picker's options: each connection's models under its name, or a note of why it has none;
    for models that are files, the node that reads one, or the swap to it. */
export function modelOptions(groups: ModelGroup[], kind: string, files?: FilesNode): AutocompleteOption[] {
	return groups.flatMap((g) => {
		const group = g.label === g.name ? g.name : t('{connection} ({kind})', { connection: g.name, kind: g.label });
		if (g.files && files && !g.models.length) {
			const values = { connection: g.name, kind: kindName(kind), node: files.label };
			return files.swap
				? [{ value: `${g.connection}:`, label: t('Swap for {node}', values), detail: t('{connection}\'s {kind} models are files', values), group, action: files.swap }]
				: [{ value: `${g.connection}:`, label: t('{connection}\'s {kind} models are files: use {node}', values), group, note: true }];
		}
		if (g.error || !g.models.length) {
			// JIG's own is listed before it has one, to say where models are added.
			const own = g.kind === 'jig';
			const note = g.error ?? (kind
				? (own ? t('No {kind} models yet: add one in Preferences › AI › Add Model', { kind: kindName(kind) }) : t('No {kind} models', { kind: kindName(kind) }))
				: (own ? t('No models yet: add one in Preferences › AI › Add Model') : t('No models')));
			return [{ value: `${g.connection}:`, label: note, group, note: true }];
		}
		return g.models.map((m) => ({ value: m.value, label: m.name, group, ...(m.detail ? { detail: m.detail } : {}) }));
	});
}

/** A connection a model value is on, as the engine finds it. */
export interface ModelOn {
	id: string;
	name: string;
	/** Its kind (`jig`, `ollama`, `anthropic`), and the kind's name (JIG, Ollama, Anthropic). */
	kind: string;
	label: string;
}

/** Each value's connection by kind and value, null for none, asked once until something changes. */
const connections = $state<Record<string, ModelOn | null>>({});
/** Counts what drops them, so an answer asked for before is dropped too. */
let asked = 0;

/** The connection a model value is on, asked of the engine (`GET /api/models/connection`), so
    it's found as a run finds it: the one it names, its kind's default's, the only one, or the one
    listing a bare name. Undefined until that's known, or when none is. Reactive. */
export function modelConnection(value: string, kind: string): ModelOn | undefined {
	const key = `${kind}\n${value.trim()}`;
	if (!(key in connections) && !pending.has(key)) {
		const q = `model=${encodeURIComponent(value.trim())}&kind=${encodeURIComponent(kind)}`;
		const since = asked;
		const p = fetch(`/api/models/connection?${q}`)
			.then(async (res) => {
				const body = res.ok ? await res.json() : undefined;
				if (body && since === asked) connections[key] = body.connection;
				return undefined;
			})
			.catch(() => undefined)
			.finally(() => pending.delete(key));
		pending.set(key, p);
	}
	return connections[key] ?? undefined;
}

/** The connection a node's Model input is on, undefined when that can't be told: a model linked,
    or not known yet. */
export function nodeConnection(
	data: GraphNodeData,
	inputs: ResolvedSocket[],
	linked: (handle: string) => boolean
): ModelOn | undefined {
	const model = inputs.find((s) => s.type.id === 'model');
	if (!model || linked(model.handle)) return undefined;
	return modelConnection(String(inputValue(data, model) ?? ''), model.input?.subtype ?? 'chat');
}

/** Why a model's setting goes unused: its connection doesn't send it
    (docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses). Null when it's used, or when
    that can't be told. */
export function unusedByConnection(
	data: GraphNodeData,
	socket: ResolvedSocket,
	inputs: ResolvedSocket[],
	linked: (handle: string) => boolean
): string | null {
	const uses = socket.input?.connections;
	return uses ? notUsedOn(nodeConnection(data, inputs, linked), uses, socket.label) : null;
}

// Changed connections, defaults or keys: what's listed may be different.
onDataChange((c) => {
	// A project's own defaults are its settings.
	if (c.what === 'projects') usesChanged();
	if (!['connections', 'environment', '*'].includes(c.what)) return;
	usesChanged();
	models.groups = {};
	asked++;
	for (const key of Object.keys(connections)) delete connections[key];
	if (models.defaults) {
		models.defaults = null;
		knownDefaults();
	}
});

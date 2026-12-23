/* Agents (docs/ai/agents/agents.md) as the editors see them: shared by the Agents editor, the Chat
   editors, the Resource Manager and every agent picker, and kept current through `changed`
   announcements. Changes made here are undo steps with a reverse
   (docs/editors/window/saving-and-undo.md#undo).

   Also the tools a `tools` value gives a model, described by the engine for the tool picker
   (docs/ai/tools/choosing-tools.md). */

import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { coalesced } from '#lib/utils/coalesced.ts';
import type { EngineMessage, Missing } from '#lib/app/errors.ts';
import type { ShownPicture } from '#lib/app/appearance.svelte.ts';
import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { findPrompt } from '#lib/editors/assets/library.svelte.ts';
import { choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';
import type { InterfaceSocket, WidgetHints } from '#lib/graph/types.ts';

/** One entry of a `tools` value. */
export interface ToolEntry {
	kind: 'node' | 'workflow' | 'agent' | 'category' | 'catalogue' | 'mcp';
	/** The node type id, asset key, agent key, category name, catalogue id, or an MCP server's id
	    with its tool's name after a slash for one tool (`github/create_issue`). */
	ref: string;
	properties?: Record<string, string>;
	/** Inputs the user set, by socket id: fixed, and hidden from the model. */
	set?: Record<string, unknown>;
	approval?: Approval;
	/** A catalogue's sub-catalogues too. */
	children?: boolean;
}

export type Approval = 'default' | 'ask' | 'once' | 'never';

export const APPROVALS: { value: Approval; label: string }[] = [
	{ value: 'default', get label() { return t('Default'); } },
	{ value: 'ask', get label() { return t('Always Ask'); } },
	{ value: 'once', get label() { return t('Ask Once per Chat'); } },
	{ value: 'never', get label() { return t('Never Ask'); } }
];

/** One entry of a `skills` value. */
export interface SkillEntry {
	kind: 'skill' | 'catalogue';
	ref: string;
	children?: boolean;
}

/** An input of a tool, as the picker lists it. */
export interface ToolInput {
	socket: string;
	name: string;
	type: string;
	description?: string;
	default?: unknown;
	options?: string[];
	secret?: boolean;
}

/** A tool as the engine resolved it: what the model is told, and whether it can be used. */
export interface ToolInfo {
	key: string;
	kind: 'node' | 'workflow' | 'agent';
	ref: string;
	label: string;
	/** The name the model calls it by. */
	name: string;
	description: string;
	available: boolean;
	why?: string;
	/** `why` as its message (docs/architecture/i18n/engine.md#the-engines-messages). */
	why_said?: EngineMessage;
	/** What it changes, in a few words each; empty for a tool that changes nothing. */
	side_effects: string[];
	approval: Approval;
	/** Inputs the user set. */
	set: string[];
	parameters: { properties: Record<string, unknown>; required: string[] };
	inputs: ToolInput[];
	/** The schema's size in characters, sent with every call. */
	size: number;
}

/** What a workflow an agent or automation runs takes (`Operations.target_info`). */
export interface TargetInfo extends Missing {
	key: string;
	name?: string;
	kind?: 'agent';
	workflow?: { id: string; name: string };
	inputs?: InterfaceSocket[];
	/** What it gives: a behaviour's Reply and History, then its own outputs. */
	outputs?: InterfaceSocket[];
	usage?: 'workflow' | 'behaviour';
	icon?: string | null;
	/** How each input's widget looks, from what it's linked to inside. */
	hints?: Record<string, WidgetHints>;
}

export interface AgentInfo {
	key: string;
	id: string;
	type: 'agent';
	name: string;
	/** Its behaviour, by link key. */
	behaviour: string;
	/** Its values for the behaviour's inputs, by socket id: `agent_model`, `agent_system`,
	    `agent_tools`, `agent_skills`, and the behaviour's own (its Other Settings). */
	values: Record<string, unknown>;
	/** A prompt asset, by key, whose text is its System Prompt in place of `agent_system`
	    (kept for going back); null for that one. */
	prompt: string | null;
	/** Its prompt's variables set here, by variable id; the rest are the prompt's defaults. */
	prompt_variables?: Record<string, unknown>;
	/** How its tools set to Default ask before changing things; each can set its own. */
	tool_approval: Approval;
	icon: string | null;
	/** Its icon's colour: `primary`, `accent` or `#rrggbb`; null for the text's. */
	icon_colour?: string | null;
	greeting: string;
	/** The voice its replies are read aloud in, one of Speak Text's by key; empty for Phonon's
	    default (docs/editors/chat/composer.md#reading-aloud). */
	voice?: string;
	/** Shown at the top of the Chats list, to start a chat with it in a click. */
	pinned: boolean;
	/** Its pictures: file names in its folder (`pictureUrl`). */
	avatar: string | null;
	background: string | null;
	/** How its chat background is shown: 0–100 % and 0–40 px. */
	background_dim: number;
	background_blur: number;
	/** The user's notes on it (docs/editors/agents.md#body). Agents don't read them. */
	properties: AgentProperty[];
	catalogue?: string | null;
	description?: string;
	/** Offered as a tool to other agents (docs/library/assets.md#kinds). */
	asset: boolean;
	/** Its own folder, holding its pictures. */
	folder: string;
	author?: string;
	licence?: string;
	copyright?: string;
	tags?: string[];
	/** Its preview picture, while it's an asset (docs/library/assets.md#previews). */
	preview?: string;
	updated: string;
	base: TargetInfo;
}

/** A note, as Blender's custom properties: kept with the agent for the user; agents don't read
    them. */
export interface AgentProperty {
	name: string;
	type: 'text' | 'number' | 'link';
	value: string | number;
}

export type PictureSlot = 'avatar' | 'background';

/** Where one of an agent's pictures is shown from. Names are by content, so they're cached. */
export const pictureUrl = (a: AgentInfo, slot: PictureSlot): string | undefined =>
	a[slot] ? `/api/agents/${encodeURIComponent(a.id)}/pictures/${encodeURIComponent(a[slot]!)}` : undefined;

/** An agent's chat background, dimmed and blurred as it says; none when it has none. */
export function agentBackground(a: AgentInfo | undefined): ShownPicture | undefined {
	const picture = a && pictureUrl(a, 'background');
	if (a && picture) return { picture, dim: a.background_dim ?? 50, blur: a.background_blur ?? 0 };
}

export const agents = $state<{ list: AgentInfo[]; loaded: boolean; default_behaviour: string }>({
	list: [],
	loaded: false,
	default_behaviour: ''
});

export const findAgent = (key: string | null | undefined) =>
	key ? agents.list.find((a) => a.key === key || a.id === key) : undefined;

async function call<T>(method: string, path: string, body?: unknown): Promise<T | null> {
	return engineCall<T>(method, path, body, { record: 'agents' });
}

/** Read the agents again, once at a time and once more if asked meanwhile (`coalesced`). */
export const loadAgents = coalesced(async () => {
	try {
		const res = await fetch('/api/agents');
		if (!res.ok) throw new Error(`engine responded ${res.status}`);
		const body = (await res.json()) as { agents: AgentInfo[]; behaviours: Record<string, AgentInfo['base']>; default_behaviour: string };
		// Each behaviour comes once, for every agent on it (QA-158).
		agents.list = body.agents.map((a) => ({ ...a, base: body.behaviours[a.behaviour] ?? a.base }));
		agents.default_behaviour = body.default_behaviour;
		agents.loaded = true;
	} catch {
		/* the engine is away: keep what we have */
	}
});

/** An agent's document fields, as they're written back to undo a change. */
function fields(a: AgentInfo): Record<string, unknown> {
	return {
		name: a.name,
		behaviour: a.behaviour,
		values: a.values,
		// A prompt that's gone can't be given back: its written text is used instead.
		prompt: a.prompt && findPrompt(a.prompt) ? a.prompt : null,
		// Only the variables its prompt has: the engine turns away the rest.
		prompt_variables: Object.fromEntries(Object.entries(a.prompt_variables ?? {})
			.filter(([id]) => findPrompt(a.prompt ?? '')?.variables.some((v) => v.id === id))),
		tool_approval: a.tool_approval ?? 'default',
		icon: a.icon,
		icon_colour: a.icon_colour ?? null,
		greeting: a.greeting,
		voice: a.voice ?? '',
		pinned: !!a.pinned,
		avatar: a.avatar ?? null,
		background: a.background ?? null,
		background_dim: a.background_dim ?? 50,
		background_blur: a.background_blur ?? 0,
		properties: a.properties ?? [],
		description: a.description ?? '',
		catalogue: a.catalogue ?? null,
		// null: not an asset (docs/library/assets.md#kinds).
		asset: a.asset
			? { author: a.author ?? '', licence: a.licence ?? '', copyright: a.copyright ?? '', tags: a.tags ?? [], preview: a.preview ?? '' }
			: null
	};
}

/** A new agent on the default behaviour; undoing deletes it. */
export async function createAgent(data: Record<string, unknown> = {}, name = t('New Agent')): Promise<AgentInfo | null> {
	const made = await call<AgentInfo>('POST', '/api/agents', { name: newName('Agent'), ...data });
	if (!made) return null;
	agents.list = [...agents.list.filter((a) => a.key !== made.key), made].sort((a, b) => a.name.localeCompare(b.name));
	const doc = { id: made.id, ...fields(made) };
	history.push({
		name,
		undo: async () => void (await call('DELETE', `/api/agents/${made.id}`)),
		redo: async () => void (await call('POST', '/api/agents', doc))
	});
	return made;
}

/** Change an agent: `values` merge (null removes one); the rest replace. Undoing puts back
    what it was. */
export async function updateAgent(a: AgentInfo, changes: Record<string, unknown>, name = t('Change Agent')): Promise<AgentInfo | null> {
	const into = history.into;
	const before = fields(a);
	// Values that are new get removed again on undo.
	const values = changes.values as Record<string, unknown> | undefined;
	const undoValues = values
		? Object.fromEntries(Object.keys(values).map((k) => [k, k in a.values ? a.values[k] : null]))
		: undefined;
	const done = await call<AgentInfo>('PATCH', `/api/agents/${a.id}`, changes);
	if (!done) return null;
	agents.list = agents.list.map((x) => (x.key === done.key ? done : x));
	const undo: Record<string, unknown> = {};
	for (const k of Object.keys(changes)) {
		if (k === 'values') undo.values = undoValues;
		else if (k === 'prompt_variables') {
			// Each set back to what it was, or to the prompt's default.
			const was = a.prompt_variables ?? {};
			undo[k] = Object.fromEntries(Object.keys(changes[k] as object).map((id) => [id, was[id] ?? null]));
		}
		else if (k in before) undo[k] = before[k];
		else undo[k] = (before.asset as Record<string, unknown> | null)?.[k];
	}
	history.push({
		name,
		undo: async () => void (await call('PATCH', `/api/agents/${a.id}`, undo)),
		redo: async () => void (await call('PATCH', `/api/agents/${a.id}`, changes))
	}, into);
	return done;
}

/** Show a picture file as the agent's avatar or its chats' background (null removes it). The
    engine copies it into the agent's folder; undoing shows the one before, which is kept there. */
export async function setAgentPicture(a: AgentInfo, slot: PictureSlot, path: string | null): Promise<AgentInfo | null> {
	const was = a[slot] ?? null;
	const done = await call<AgentInfo>('PUT', `/api/agents/${a.id}/pictures/${slot}`, { path });
	if (!done) return null;
	agents.list = agents.list.map((x) => (x.key === done.key ? done : x));
	const now = done[slot] ?? null;
	const names = slot === 'avatar' ? [t('Set Avatar'), t('Remove Avatar')] : [t('Set Chat Background'), t('Remove Chat Background')];
	history.push({
		name: path ? names[0] : names[1],
		undo: async () => void (await call('PATCH', `/api/agents/${a.id}`, { [slot]: was })),
		redo: async () => void (await call('PATCH', `/api/agents/${a.id}`, { [slot]: now }))
	});
	return done;
}

/** Choose a picture file for the agent's avatar or its chats' background, in the file dialog. */
export function chooseAgentPicture(a: AgentInfo, slot: PictureSlot): void {
	choosePicture({
		title: slot === 'avatar' ? t('Avatar for “{name}”', { name: a.name }) : t('Chat background for “{name}”', { name: a.name }),
		action: t('Use Picture'),
		action_icon: 'lucide:image',
		onpick: (path) => void setAgentPicture(a, slot, path)
	});
}

/** A copy of an agent, named “… Copy”, as an asset only if it is. Its pictures are copied too. */
export async function duplicateAgent(a: AgentInfo): Promise<AgentInfo | null> {
	const { avatar: _a, background: _b, ...rest } = fields(a);
	const made = await createAgent({ ...rest, name: newName('{name} Copy', { name: a.name }) }, t('Duplicate Agent'));
	if (!made) return null;
	// Pictures go through the engine, which copies them into the new agent's folder.
	let copy: AgentInfo = made;
	for (const slot of ['avatar', 'background'] as const) {
		if (!a[slot]) continue;
		const done = await call<AgentInfo>('PUT', `/api/agents/${made.id}/pictures/${slot}`, { path: `${a.folder}/${a[slot]}` });
		if (done) copy = done;
	}
	agents.list = agents.list.map((x) => (x.key === copy.key ? copy : x));
	return copy;
}

/** Delete an agent; undoing makes it again with the same id. Its chats stay. */
export async function deleteAgent(a: AgentInfo): Promise<boolean> {
	const into = history.into;
	const done = await call('DELETE', `/api/agents/${a.id}`);
	if (!done) return false;
	agents.list = agents.list.filter((x) => x.key !== a.key);
	const doc = { id: a.id, ...fields(a) };
	history.push({
		name: t('Delete Agent'),
		deletes: true,
		undo: async () => void (await call('POST', '/api/agents', doc)),
		redo: async () => void (await call('DELETE', `/api/agents/${a.id}`))
	}, into);
	return true;
}

// ── Tools ────────────────────────────────────────────────────────────────────

const described = new Map<string, Promise<ToolInfo[]>>();

/** What a `tools` value gives a model: each tool, whether it can be used, and its schema's
    size. Kept per value until anything changes. */
export function describeTools(entries: ToolEntry[]): Promise<ToolInfo[]> {
	const key = JSON.stringify(entries);
	let got = described.get(key);
	if (!got) {
		got = fetch('/api/tools', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ tools: entries })
		})
			.then((r) => (r.ok ? r.json() : { tools: [] }))
			.then((b: { tools: ToolInfo[] }) => b.tools)
			.catch(() => []);
		described.set(key, got);
	}
	return got;
}

/** A value's tool entries, whatever it holds. */
export function toolEntries(value: unknown): ToolEntry[] {
	return Array.isArray(value) ? (value.filter((e) => e && typeof e === 'object' && 'kind' in e && 'ref' in e) as ToolEntry[]) : [];
}

export function skillEntries(value: unknown): SkillEntry[] {
	return Array.isArray(value)
		? (value.filter((e) => e && typeof e === 'object' && (e.kind === 'skill' || e.kind === 'catalogue')) as SkillEntry[])
		: [];
}

// ── Following changes ────────────────────────────────────────────────────────

onDataChange((c) => {
	if (c.what === 'agents' || c.what === '*' || c.what === 'workflow' || c.what === 'catalogues') {
		described.clear();
		if (agents.loaded && (c.what === 'agents' || c.what === '*' || c.what === 'workflow')) void loadAgents();
	}
});

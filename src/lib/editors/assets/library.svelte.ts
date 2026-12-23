/* The asset library (docs/library/assets.md): the assets in the saved workflows and the catalogues
   they're sorted into. The Asset Browser shows it, and the node editor's Add menu and
   toolbar offer its assets by catalogue.

   Assets in an open workflow are shown as they are there, unsaved changes included, and
   editing one changes that workflow (it's saved with it, as Blender's current-file assets
   are). Assets in workflows that aren't open are changed in their saved files directly.
   Other workflows only ever link an asset's saved version. */

import { coalesced } from '#lib/utils/coalesced.ts';
import { onDataChange, report } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { api, findOpen, workflowName, workflows, type Workflow } from '#lib/graph/workflow.svelte.ts';
import { LINK_PREFIX, PROMPT_PREFIX } from '#lib/graph/editor.svelte.ts';
import { environment, loadEnvironment } from '#lib/editors/preferences/environment.svelte.ts';
import type { AssetMeta, AssetSummary, Catalogue, GroupInterface, LinkRef } from '#lib/graph/types.ts';
import type { ToolEntry } from '#lib/editors/chat/agents.svelte.ts';
import { assetLibraries, loadAssetLibraries } from './asset-libraries.svelte.ts';

// Skills and prompts, and the catalogues, by job.
export {
	createPrompt, createSkill, declared, deletePrompt, deleteSkill, promptId, updatePrompt, updateSkill, writePrompt, writeSkill,
	type PromptChanges
} from './skills-prompts.svelte.ts';
export {
	addCatalogue, catalogueAndChildren, cataloguePath, catalogueRows, deleteCatalogue, leafName, moveCatalogue, naming, renameCatalogue,
	type CatalogueRow
} from './catalogues.svelte.ts';

/** A skill in the library (docs/ai/skills/README.md): a folder with its SKILL.md. */
export interface SkillAsset {
	key: string;
	type: 'skill';
	name: string;
	description: string;
	catalogue: string | null;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
	preview?: string;
	/** Its SKILL.md, to open in a Text Editor. */
	path: string;
	/** What loading it lends an agent for the turn: a `tools` value. */
	tools: ToolEntry[];
	updated: string;
}

/** One of a prompt's variables: a socket of its linked group, and a `{name}` in its template. */
export interface PromptVariable {
	id: string;
	name: string;
	type: string;
	default: unknown;
	description: string;
	/** Used in the template but not declared: a string with no default. */
	found: boolean;
}

/** A prompt in the library (docs/ai/prompts.md): a template and its variables, in a
    Markdown file. A workflow links it like a group, under its key. */
export interface PromptAsset {
	key: string;
	type: 'prompt';
	name: string;
	description: string;
	catalogue: string | null;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
	preview?: string;
	/** Its file, to open in a Text Editor. */
	path: string;
	variables: PromptVariable[];
	/** Its linked group's interface: the variables in, the text out. */
	interface: GroupInterface;
	icon: string;
	/** What's wrong with its template, if anything. */
	problem: string;
	updated: string;
}

export const library = $state<{
	/** Workflow assets. Agents are in `agents.svelte.ts`. */
	assets: AssetSummary[];
	skills: SkillAsset[];
	prompts: PromptAsset[];
	catalogues: Catalogue[];
	loaded: boolean;
}>({ assets: [], skills: [], prompts: [], catalogues: [], loaded: false });

/** Drag data type for an asset dragged onto a catalogue (the node editor takes
    `asset:<key>` as an ordinary node drag, see `NODE_DRAG_TYPE`). */
export const ASSET_DRAG_TYPE = 'application/x-jig-asset';
export const CATALOGUE_DRAG_TYPE = 'application/x-jig-catalogue';
/** Every resource a drag of several selected takes, a key to a line, beside the one dragged's
    `ASSET_DRAG_TYPE`: a catalogue files them all. */
export const RESOURCES_DRAG_TYPE = 'application/x-jig-resources';

/** The Asset Browser's catalogue list: every asset, and those in no (known) catalogue. */
export const ALL = 'all';
export const UNASSIGNED = 'unassigned';

/** An asset as shown: from the saved library or an open workflow. */
export interface LibraryAsset extends AssetSummary {
	/** The workflow it's in is open: edits go there. */
	open?: Workflow;
	/** It's in the saved library, so other workflows can link it. */
	saved: boolean;
	/** The open workflow it's in has unsaved changes. */
	unsaved: boolean;
}

/** Read the library again: asked while it's read, it's read once more after (`coalesced`), so
    a large import's announcements read it twice, the last after the last. */
export const refreshLibrary = coalesced(async () => {
	try {
		// Every kind comes together (docs/library/assets.md#kinds).
		const body = await api<{ assets: (AssetSummary | SkillAsset | PromptAsset | { type: 'agent' })[]; catalogues: Catalogue[] }>('/api/assets');
		library.assets = body.assets.filter((a): a is AssetSummary => a.type === 'workflow');
		library.skills = body.assets.filter((a): a is SkillAsset => a.type === 'skill');
		library.prompts = body.assets.filter((a): a is PromptAsset => a.type === 'prompt');
		library.catalogues = body.catalogues;
		library.loaded = true;
		void loadAssetLibraries();
	} catch {
		/* the engine is away: keep what we have */
	}
});

// Catalogues changed anywhere (another tab, a workflow); workflow changes refresh the library from
// `workflow.svelte.ts`.
// A skill's or a prompt's file changed on disk (saved in a Text Editor, written by a node): its
// summary and its editor follow.
const skillFolder = (s: SkillAsset) => s.path.slice(0, s.path.lastIndexOf('/'));
const promptFolder = () => library.prompts[0]?.path.slice(0, library.prompts[0].path.lastIndexOf('/'));

/** Whether a changed file is a skill's or a prompt's (a prompt file added in the folder too). */
export function isAssetFile(p: string): boolean {
	return library.skills.some((s) => p === s.path || p === skillFolder(s)) || library.prompts.some((x) => p === x.path) || p === promptFolder();
}

/** Workflows that link a prompt follow its saved version, as they follow a workflow's. */
function followPrompts(): void {
	for (const w of workflows.open) if (Object.keys(w.doc.groups).some((k) => k.startsWith(PROMPT_PREFIX))) void w.resolveLinks();
}

onDataChange((c) => {
	if (c.what === 'catalogues' || c.what === 'assets' || c.what === '*') void refreshLibrary();
	else if (c.what === 'files' && c.paths?.some(isAssetFile)) {
		void refreshLibrary();
		const folder = promptFolder();
		if (folder && c.paths.some((p) => p.startsWith(`${folder}/`))) followPrompts();
	}
	if (c.what === 'prompt') followPrompts();
});

export function findPrompt(key: string): PromptAsset | undefined {
	return library.prompts.find((p) => p.key === key);
}

/** Where a linked definition comes from, in words: “Workflow” or the prompt “Prompt”. */
export function linkedFrom(link: LinkRef): string {
	if (link.library) return t('the library “{name}”', { name: assetLibraries.list.find((l) => l.id === link.library)?.name ?? link.library });
	if (link.prompt) return t('the prompt “{name}”', { name: findPrompt(PROMPT_PREFIX + link.prompt)?.name ?? link.prompt });
	const name = link.workflow && workflowName(link.workflow);
	return name ? t('“{name}”', { name }) : t('another workflow');
}

export const assetKey = (workflow: string, group: string) => `${LINK_PREFIX}${workflow}:${group}`;

/** Every asset: the saved library, with open workflows' assets as they are now. */
export function libraryAssets(): LibraryAsset[] {
	const saved = new Map(library.assets.map((a) => [a.key, a]));
	const out: LibraryAsset[] = [];
	const open = new Set(workflows.open.map((w) => w.id));
	for (const a of library.assets) if (!open.has(a.workflow.id)) out.push({ ...a, saved: true, unsaved: false });
	for (const wf of workflows.open) {
		const doc = wf.doc;
		for (const [gid, g] of Object.entries(doc.groups)) {
			if (!g.asset || g.link) continue;
			const key = assetKey(wf.id, gid);
			const root = gid === doc.rootId;
			out.push({
				...g.asset,
				key,
				type: 'workflow',
				name: root ? wf.name : g.name,
				workflow: { id: wf.id, name: wf.name },
				group: gid,
				root,
				interface: doc.groupIface(gid) ?? g.interface,
				updated: saved.get(key)?.updated ?? '',
				uses: saved.get(key)?.uses ?? [],
				locked: doc.locked,
				...(g.usage === 'behaviour' ? { usage: 'behaviour' as const } : {}),
				open: wf,
				saved: saved.has(key),
				unsaved: wf.dirty || !wf.persisted
			});
		}
	}
	return out.sort((a, b) => a.name.localeCompare(b.name));
}

export function findAsset(key: string): LibraryAsset | undefined {
	return libraryAssets().find((a) => a.key === key);
}

// ── Editing assets ───────────────────────────────────────────────────────────

/** Preferences' Author, Licence and Copyright (docs/library/assets.md#defaults), for a group
    marked as an asset in an open workflow: an edit of the document there, where the engine
    gives them to everything else it marks. They're the engine's settings, as it reads them. */
export const ASSET_DEFAULTS = { author: 'JIG_ASSET_AUTHOR', licence: 'JIG_ASSET_LICENCE', copyright: 'JIG_ASSET_COPYRIGHT' } as const;

export async function assetDefaults(): Promise<Partial<AssetMeta>> {
	if (!environment.loaded) await loadEnvironment();
	const out: Partial<AssetMeta> = {};
	for (const [key, name] of Object.entries(ASSET_DEFAULTS) as [keyof typeof ASSET_DEFAULTS, string][]) {
		const value = environment.variables.find((v) => v.name === name)?.value?.trim();
		if (value) out[key] = value;
	}
	return out;
}

const META_KEYS = ['catalogue', 'description', 'author', 'licence', 'copyright', 'tags'] as const;

export function assetMeta(a: AssetMeta): AssetMeta {
	return Object.fromEntries(META_KEYS.filter((k) => a[k] !== undefined).map((k) => [k, a[k]])) as AssetMeta;
}

/** Change an asset of a workflow that isn't open, in its saved file, as an undo step whose
    reverse puts back what was there (docs/editors/window/saving-and-undo.md#undo). */
function patchStep(a: LibraryAsset, name: string, body: { name?: string; asset?: AssetMeta | null }): Promise<void> {
	const was = { ...(body.name !== undefined ? { name: a.name } : {}), ...(body.asset !== undefined ? { asset: assetMeta(a) } : {}) };
	const now = { ...a, ...(body.asset ?? {}), ...(body.name ? { name: body.name } : {}) } as LibraryAsset;
	const into = history.into;
	return patch(a, body).then((ok) => {
		if (ok)
			history.push({
				name,
				undo: async () => void (await patch(now, was, true)),
				redo: async () => void (await patch(a, body, true))
			}, into);
	});
}

async function patch(a: LibraryAsset, body: { name?: string; asset?: AssetMeta | null }, quiet = false): Promise<boolean> {
	// Show the change at once; the index catches up after.
	library.assets = library.assets.flatMap((s) => {
		if (s.key !== a.key) return [s];
		if (body.asset === null) return [];
		return [{ ...s, ...(body.asset ?? {}), ...(body.name ? { name: body.name } : {}) }];
	});
	try {
		await api(`/api/workflows/${encodeURIComponent(a.workflow.id)}/groups/${encodeURIComponent(a.group)}`, {
			method: 'PATCH',
			body: JSON.stringify(body)
		});
		return true;
	} catch (e) {
		await refreshLibrary();
		if (quiet) throw e;
		report('error', rpt("Couldn't change “{name}”: {error}", { name: a.name, error: e instanceof Error ? e.message : String(e) }));
		return false;
	}
}

/** Change an asset's metadata. */
export async function updateAsset(a: LibraryAsset, change: Partial<AssetMeta>): Promise<void> {
	const next = { ...assetMeta(a), ...change };
	const wf = a.open ?? findOpen(a.workflow.id);
	if (wf) wf.doc.editorFor(a.group).setAsset(a.group, next);
	else await patchStep(a, t('Change Asset'), { asset: next });
}

/** Rename an asset: its group, or the workflow for a whole-workflow asset. */
export function renameAsset(a: LibraryAsset, name: string): void {
	name = name.trim();
	if (!name || name === a.name) return;
	const wf = a.open ?? findOpen(a.workflow.id);
	if (wf && a.root) wf.name = name;
	else if (wf) wf.doc.editorFor(a.group).setGroupName(a.group, name);
	else void patchStep(a, t('Rename Asset'), { name });
}

/** Blender's Clear Asset: it stays a group, it's just no longer offered. Links to it
    keep working. */
export async function clearAsset(a: LibraryAsset): Promise<void> {
	const wf = a.open ?? findOpen(a.workflow.id);
	if (wf) wf.doc.editorFor(a.group).setAsset(a.group, null);
	else await patchStep(a, t('Clear Asset'), { asset: null });
}

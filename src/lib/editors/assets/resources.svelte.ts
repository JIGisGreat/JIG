/* Resources (docs/editors/resource-manager.md): everything the user has made, asset or not.
   Every saved workflow (and open ones as they are now), groups that are assets, agents, skills
   and prompts, built from the lists the editor already keeps, so open workflows' unsaved changes
   show at once, and images kept as resources. Any resource can be filed in a catalogue; being an asset is what offers it for
   reuse (docs/library/assets.md#catalogues). */

import { onDataChange, type DataChange } from '#lib/app/engine.svelte.ts';
import { kindOf } from '#lib/app/kinds.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { workflowIcon } from '#lib/graph/icons.ts';
import { AGENT_PREFIX } from '#lib/graph/add-items.ts';
import { api, workflows, type Workflow } from '#lib/graph/workflow.svelte.ts';
import { agents, type AgentInfo } from '#lib/editors/chat/agents.svelte.ts';
import { dashboards, type DashboardInfo } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { everyComponent, layouts, layoutIcon, typeName, type LayoutInfo } from '#lib/editors/layout/layouts.svelte.ts';
import { themes, type ThemeInfo } from '#lib/editors/theme/themes.svelte.ts';
import { fonts, type FontInfo } from '#lib/editors/theme/fonts.svelte.ts';
import { fontResource, themeResource } from './look-resources.ts';
import { workspaceResource } from './workspace-resources.ts';
import { savedWorkspaces, type SavedWorkspace } from '#lib/app/layout.svelte.ts';
import type { LibraryItem } from './asset-libraries.svelte.ts';
import { imageResources, type ImageResource } from './images.svelte.ts';
import { assetKey, library, libraryAssets, type LibraryAsset, type PromptAsset, type SkillAsset } from './library.svelte.ts';

/** The kinds the Resource Manager lists, in its order. A behaviour is a workflow whose
    usage is Agent, listed apart because it's picked for agents rather than run. */
export type ResourceKind = 'workflow' | 'behaviour' | 'agent' | 'skill' | 'prompt' | 'dashboard' | 'layout' | 'workspace' | 'theme' | 'font' | 'image';

/** The icons of the kinds a package carries too are `kindOf`'s, so they're drawn alike everywhere;
    behaviours and images aren't one. */
export const KINDS: { kind: ResourceKind; label: string; icon: string }[] = [
	{ kind: 'workflow', get label() { return t('Workflows'); }, icon: kindOf('workflow').icon },
	{ kind: 'behaviour', get label() { return t('Behaviours'); }, icon: 'lucide:bot-message-square' },
	{ kind: 'agent', get label() { return t('Agents'); }, icon: kindOf('agent').icon },
	{ kind: 'skill', get label() { return t('Skills'); }, icon: kindOf('skill').icon },
	{ kind: 'prompt', get label() { return t('Prompts'); }, icon: kindOf('prompt').icon },
	{ kind: 'dashboard', get label() { return t('Dashboards'); }, icon: kindOf('dashboard').icon },
	{ kind: 'layout', get label() { return t('Layouts'); }, icon: kindOf('layout').icon },
	{ kind: 'workspace', get label() { return t('Workspaces'); }, icon: kindOf('workspace').icon },
	{ kind: 'theme', get label() { return t('Themes'); }, icon: kindOf('theme').icon },
	{ kind: 'font', get label() { return t('Fonts'); }, icon: kindOf('font').icon },
	{ kind: 'image', get label() { return t('Images'); }, icon: 'lucide:image' }
];

export interface Resource {
	key: string;
	kind: ResourceKind;
	name: string;
	catalogue: string | null;
	description: string;
	/** Offered for reuse. Skills and prompts always are, images never. */
	asset: boolean;
	icon: string;
	/** A line under the name: what it is, or where. */
	sub: string;
	tags: string[];
	author: string;
	/** Its preview picture's name (docs/library/assets.md#previews), if it has one. */
	preview?: string;
	/** When it last changed, as saved (ISO). */
	updated: string;
	locked?: boolean;
	/** Its workflow is open with unsaved changes, or was never saved. */
	unsaved?: boolean;
	/** For a workflow: its id, the group, whether it's the root, and the open workflow. */
	workflow?: { id: string; name: string; group: string; root: boolean; open?: Workflow; saved: boolean };
	/** The workflow asset, when it is one: the Add menu's and the sidebar's view of it. */
	libraryAsset?: LibraryAsset;
	agent?: AgentInfo;
	dashboard?: DashboardInfo;
	layout?: LayoutInfo;
	workspace?: SavedWorkspace;
	theme?: ThemeInfo;
	font?: FontInfo;
	skill?: SkillAsset;
	prompt?: PromptAsset;
	image?: ImageResource;
	/** In an asset library, not this install: read only, appended or linked
	    (docs/library/assets.md#asset-libraries). */
	library?: { id: string; name: string };
	item?: LibraryItem;
}

const TIPS: Record<ResourceKind, () => string> = {
	workflow: () => tip('Double-click to open it.'),
	behaviour: () => tip('Double-click to open it.'),
	agent: () => tip('Double-click to chat with it.'),
	skill: () => tip('Double-click to edit its SKILL.md.'),
	prompt: () => tip('Double-click to edit it.'),
	dashboard: () => tip('Double-click to show it.'),
	layout: () => tip('Double-click to edit it; drag it onto a dashboard to place it.'),
	workspace: () => tip('Double-click, or drag it onto the workspace tabs, to add it as a tab.'),
	theme: () => tip('A whole look: colours in both sides, sizes, fonts and shadows.'),
	font: () => tip('A font family, its weights and styles: a theme uses it by its name.'),
	image: () => tip('Double-click to see it full size.')
};

/** What a tile's tooltip says it does on a double-click. */
export const resourceTip = (r: Resource): string => (r.library ? tip('In an asset library: right-click it to append it to this install.') : TIPS[r.kind]());

/** What dragging it onto a node editor adds, if anything: a workflow asset or a prompt as a linked
    group, an agent as a Send to Agent node, an image as a Load Image (docs/editors/resource-manager.md). */
export function nodeDrag(r: Resource): string | null {
	if (r.library) return r.item?.type === 'workflow' || r.item?.type === 'prompt' ? `asset:${r.key}` : null;
	if ((r.workflow && r.asset) || r.prompt) return `asset:${r.key}`;
	if (r.agent) return `${AGENT_PREFIX}${r.agent.key}`;
	if (r.image) return r.key;
	return null;
}

const workflowKind = (usage?: string): ResourceKind => (usage === 'behaviour' ? 'behaviour' : 'workflow');

/** Every resource, by name. */
export function allResources(): Resource[] {
	const out: Resource[] = [];
	const assets = libraryAssets();
	const assetByKey = new Map(assets.map((a) => [a.key, a]));
	const open = new Map(workflows.open.map((w) => [w.id, w]));

	// Whole workflows: open ones as they are now, the rest as saved.
	for (const wf of workflows.open) {
		const root = wf.doc.groupDef(wf.doc.rootId);
		const key = assetKey(wf.id, wf.doc.rootId);
		const a = assetByKey.get(key);
		const summary = workflows.saved.find((s) => s.id === wf.id);
		const saved = !!summary;
		out.push({
			key,
			kind: workflowKind(root?.usage),
			name: wf.name,
			catalogue: (root?.asset ? root.asset.catalogue : wf.doc.catalogue) ?? null,
			description: root?.asset?.description ?? '',
			asset: !!root?.asset,
			icon: workflowIcon({ usage: root?.usage, locked: wf.doc.locked }),
			sub: root?.usage === 'behaviour' ? t('Behaviour') : t('Workflow'),
			tags: root?.asset?.tags ?? [],
			author: root?.asset?.author ?? '',
			preview: root?.asset?.preview,
			updated: summary?.updated ?? '',
			locked: wf.doc.locked,
			unsaved: wf.dirty || !wf.persisted,
			workflow: { id: wf.id, name: wf.name, group: wf.doc.rootId, root: true, open: wf, saved },
			libraryAsset: a
		});
	}
	for (const s of workflows.saved) {
		if (open.has(s.id)) continue;
		const a = assets.find((x) => x.workflow.id === s.id && x.root);
		const key = a?.key ?? assetKey(s.id, 'root');
		out.push({
			key,
			kind: workflowKind(s.usage),
			name: s.name,
			catalogue: s.catalogue ?? null,
			description: s.description ?? '',
			asset: !!s.asset,
			icon: workflowIcon({ usage: s.usage, locked: s.locked }),
			sub: s.usage === 'behaviour' ? t('Behaviour') : t('Workflow'),
			tags: a?.tags ?? [],
			author: a?.author ?? '',
			preview: s.preview,
			updated: s.updated,
			locked: s.locked,
			workflow: { id: s.id, name: s.name, group: a?.group ?? 'root', root: true, saved: true },
			libraryAsset: a
		});
	}
	// Groups inside workflows are resources only as assets.
	for (const a of assets) {
		if (a.root) continue;
		out.push({
			key: a.key,
			kind: workflowKind(a.usage),
			name: a.name,
			catalogue: a.catalogue ?? null,
			description: a.description ?? '',
			asset: true,
			icon: workflowIcon({ usage: a.usage, root: false }),
			sub: t('Group in {name}', { name: a.workflow.name }),
			tags: a.tags ?? [],
			author: a.author ?? '',
			preview: a.preview,
			updated: a.updated,
			locked: a.locked,
			unsaved: a.unsaved,
			workflow: { id: a.workflow.id, name: a.workflow.name, group: a.group, root: false, open: a.open, saved: a.saved },
			libraryAsset: a
		});
	}
	for (const a of agents.list) out.push(agentResource(a));
	for (const d of dashboards.list) out.push(dashboardResource(d));
	for (const w of layouts.list) out.push(layoutResource(w));
	for (const w of savedWorkspaces()) out.push(workspaceResource(w));
	for (const x of themes.list) out.push(themeResource(x));
	for (const x of fonts.list) out.push(fontResource(x));
	for (const s of library.skills) {
		out.push({
			key: s.key,
			kind: 'skill',
			name: s.name,
			catalogue: s.catalogue,
			description: s.description,
			asset: true,
			icon: kindOf('skill').icon,
			sub: t('Skill'),
			tags: s.tags,
			author: s.author,
			preview: s.preview,
			updated: s.updated,
			skill: s
		});
	}
	for (const p of library.prompts) {
		out.push({
			key: p.key,
			kind: 'prompt',
			name: p.name,
			catalogue: p.catalogue,
			description: p.description,
			asset: true,
			icon: p.icon,
			sub: p.variables.length ? t('Prompt · {variables}', { variables: listOf(p.variables.map((v) => v.name)) }) : t('Prompt'),
			tags: p.tags,
			author: p.author,
			preview: p.preview,
			updated: p.updated,
			prompt: p
		});
	}
	for (const i of imageResources.list) out.push(imageResource(i));
	return out.sort((a, b) => a.name.localeCompare(b.name));
}

export function imageResource(i: ImageResource): Resource {
	return {
		key: i.key,
		kind: 'image',
		name: i.name,
		catalogue: i.catalogue,
		description: i.description,
		asset: false,
		icon: 'lucide:image',
		sub: i.width ? t('Image · {width} × {height}', { width: i.width, height: i.height }) : t('Image'),
		tags: [],
		author: '',
		updated: i.updated,
		image: i
	};
}

/** An agent as a resource: the Agents editor's, so it needn't build the whole list. */
export function agentResource(a: AgentInfo): Resource {
	return {
		key: a.key,
		kind: 'agent',
		name: a.name,
		catalogue: a.catalogue ?? null,
		description: a.description ?? '',
		asset: a.asset,
		icon: a.icon || 'lucide:bot',
		sub: (a.values.agent_model as string) || t('Agent'),
		tags: a.tags ?? [],
		author: a.author ?? '',
		preview: a.asset ? a.preview : undefined,
		updated: a.updated,
		agent: a
	};
}

export function dashboardResource(d: DashboardInfo): Resource {
	const n = d.placements.length;
	return {
		key: d.key,
		kind: 'dashboard',
		name: d.name,
		catalogue: d.catalogue ?? null,
		description: d.description ?? '',
		asset: d.asset,
		icon: d.icon || 'lucide:layout-dashboard',
		sub: n ? t(['Dashboard · {n} widget', 'Dashboard · {n} widgets'], { n }) : t('Dashboard'),
		tags: d.tags ?? [],
		author: d.author ?? '',
		preview: d.asset ? d.preview : undefined,
		updated: d.updated,
		dashboard: d
	};
}

export function layoutResource(w: LayoutInfo): Resource {
	const n = everyComponent(w).length;
	return {
		key: w.key,
		kind: 'layout',
		name: w.name,
		catalogue: w.catalogue ?? null,
		description: w.description ?? '',
		asset: w.asset,
		icon: layoutIcon(w),
		sub: n ? t(['{type} · {n} component', '{type} · {n} components'], { type: typeName(w.type), n }) : typeName(w.type),
		tags: w.tags ?? [],
		author: w.author ?? '',
		preview: w.asset ? w.preview : undefined,
		updated: w.updated,
		layout: w
	};
}

// ── Deleting ─────────────────────────────────────────────────────────────────

/** Delete's tooltip for one, in the language shown. */
export function deleteTip(r: Resource): string {
	if (r.workflow && !r.workflow.root) return tip('Delete this group');
	const tips: Record<Resource['kind'], () => string> = {
		workflow: () => tip('Delete this workflow'), behaviour: () => tip('Delete this behaviour'), agent: () => tip('Delete this agent'), skill: () => tip('Delete this skill'),
		prompt: () => tip('Delete this prompt'), dashboard: () => tip('Delete this dashboard'), layout: () => tip('Delete this layout'), workspace: () => tip('Delete this saved workspace'), theme: () => tip('Delete this theme'), font: () => tip('Delete this font and its files'), image: () => tip('Delete this image')
	};
	return tips[r.kind]();
}

/** Delete's label for one, in the language shown. */
export function deleteLabel(r: Resource): string {
	if (r.workflow && !r.workflow.root) return t('Delete Group');
	const labels: Record<Resource['kind'], () => string> = {
		workflow: () => t('Delete Workflow'), behaviour: () => t('Delete Behaviour'), agent: () => t('Delete Agent'), skill: () => t('Delete Skill'),
		prompt: () => t('Delete Prompt'), dashboard: () => t('Delete Dashboard'), layout: () => t('Delete Layout'), workspace: () => t('Delete Saved Workspace'), theme: () => t('Delete Theme'), font: () => t('Delete Font'), image: () => t('Delete Image')
	};
	return labels[r.kind]();
}

/** Why it can't be deleted here, if it can't (docs/editors/resource-manager.md#deleting). */
export function deleteWhyNot(r: Resource): string | undefined {
	if (r.library) return tip('In the library “{name}”, which is read only', { name: r.library.name });
	if (r.workflow && !r.workflow.root) return tip('A group inside “{name}”: remove it in its node editor, or Clear Asset', { name: r.workflow.name });
	if (r.theme?.built_in) return tip('Built in: JIG’s own themes are always there');
	if (r.locked) return tip('Locked: unlock it to delete it');
	return undefined;
}

// ── Users ────────────────────────────────────────────────────────────────────

/** Something that uses a resource: a document that names it (docs/editors/resource-manager.md#users). */
export interface ResourceUser {
	kind: 'workflow' | 'agent' | 'dashboard' | 'layout' | 'skill' | 'prompt' | 'automation' | 'tasks' | 'site';
	/** Its key; an automation's or a task list's id. */
	key: string;
	name: string;
}

/** Each resource's users by key, as the engine finds them in what's saved. Read while a
    Resource Manager shows them (`followUsers`). */
export const usage = $state<{ users: Record<string, ResourceUser[]>; read: boolean }>({ users: {}, read: false });

/** What a user can be: a change to any of these can change who uses what. */
const NAMERS = new Set<DataChange['what']>(['workflow', 'agents', 'assets', 'prompt', 'dashboards', 'layouts', 'images', 'automations', 'tasks', 'sites', 'reset', '*']);

let following = 0;
let stop: (() => void) | null = null;
let soon: ReturnType<typeof setTimeout> | undefined;

async function readUsers(): Promise<void> {
	try {
		const body = await api<{ resources: { key: string; users: ResourceUser[] }[] }>('/api/resources');
		usage.users = Object.fromEntries(body.resources.map((r) => [r.key, r.users]));
		usage.read = true;
	} catch {
		// The engine's away: the counts stay as they were.
	}
}

/** Keep `usage` current while the caller shows it, read again shortly after anything that can
    name a resource changes; returns the stop function, for an `$effect`. */
export function followUsers(): () => void {
	if (following++ === 0) {
		void readUsers();
		stop = onDataChange((c) => {
			if (!NAMERS.has(c.what) || c.view) return;
			clearTimeout(soon);
			soon = setTimeout(() => void readUsers(), 300);
		});
	}
	return () => {
		if (--following > 0) return;
		stop?.();
		stop = null;
		clearTimeout(soon);
	};
}

export {
	changeAssetMeta, clearResourceAsset, detailsTaken, fileResource, markAsset, renameResource, resourceMeta, setCatalogue
} from './resource-edits.svelte.ts';

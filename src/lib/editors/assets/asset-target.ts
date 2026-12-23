/* Mark as Asset and Clear Asset (docs/library/assets.md#assets), the same everywhere: every
   menu, right-click and list that offers them makes its items with `assetItems`, and every
   sidebar its Asset section with `AssetSection.svelte`, from an `AssetTarget`. A kind added
   later gets every place at once. Skills and prompts are always assets, and images never are, so
   they have neither. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { GraphEditor } from '#lib/graph/editor.svelte.ts';
import { LINK_PREFIX } from '#lib/graph/editor/view.svelte.ts';
import type { Workflow } from '#lib/graph/workflow/open-workflow.svelte.ts';
import type { AssetMeta } from '#lib/graph/types.ts';
import type { GraphDoc } from '#lib/graph/editor.svelte.ts';
import { snapshotGroup } from '#lib/graph/snapshot.ts';
import { snapshotWorkspace } from '#lib/app/workspace-snapshot.ts';
import { assetDefaults } from './library.svelte.ts';
import { changeAssetMeta, clearResourceAsset, markAsset, resourceMeta, type Resource, type ResourceKind } from './resources.svelte.ts';

/** A resource's kind, or a group inside a workflow (an asset only once it's marked). */
export type AssetKind = ResourceKind | 'group';

/** Something that can be an asset, and how it's marked, cleared and described. */
export interface AssetTarget {
	kind: AssetKind;
	asset: boolean;
	/** It can't be changed here (a locked workflow, a linked group). */
	readonly?: boolean;
	meta: AssetMeta;
	mark: () => void;
	clear: () => void;
	change: (c: Partial<AssetMeta>) => void;
	/** What Draft Description runs over (docs/library/assets.md#drafting-a-description); none
	    leaves the button out. */
	describe?: Describe;
	/** What it's called and its kind's icon, for its preview (docs/library/assets.md#previews). */
	name?: string;
	icon?: string;
	/** The asset library it's in, whose previews it shows (docs/library/assets.md#asset-libraries). */
	library?: string;
	/** Generate Preview's drawing of it; none (not a workflow open here) leaves the button out. */
	generate?: () => Promise<Blob | null>;
	/** What Generate Preview draws, for its tooltip, where it isn't nodes and links. */
	drawn?: string;
}

/** The asset Draft Description describes: its key (none, never saved: the button's greyed),
    its name for messages, and what's unsaved, read when it's pressed. */
export interface Describe {
	key: string | undefined;
	name: string;
	draft?: () => unknown;
}

/** Kinds that are always assets, and why. */
export const ALWAYS: Partial<Record<AssetKind, string>> = {
	get skill() { return tip('A skill is always an asset: agents are given skills from the library.'); },
	get prompt() { return tip('A prompt is always an asset: workflows and chats use prompts from the library.'); },
	get theme() { return tip('A theme is always an asset: the window and Layouts pick themes from the library.'); },
	get font() { return tip('A font is always an asset: themes use fonts from the library by their names.'); }
};

/** Kinds that are never assets, and why. */
export const NEVER: Partial<Record<AssetKind, string>> = {
	get image() { return tip('An image isn’t an asset: it’s offered wherever a picture is picked.'); }
};

/** What being an asset does for each kind: Mark as Asset's description. */
const OFFER: Record<AssetKind, string> = {
	get workflow() { return tip('Offer it in other workflows’ Add menus, and as a tool for agents'); },
	get behaviour() { return tip('Offer it where an agent’s behaviour is chosen'); },
	get group() { return tip('Offer it in Add menus, and as a tool for agents'); },
	get agent() { return tip('Offer it as a tool to other agents'); },
	get dashboard() { return tip('Offer it for reuse, and to others when shared'); },
	get layout() { return tip('Offer it in every dashboard’s Add menu, and to others when shared'); },
	get workspace() { return tip('Offer it to others when shared, with the workflows its node editors show'); },
	skill: '',
	prompt: '',
	theme: '',
	font: '',
	image: ''
};

/** The sidebar's line while it isn't one: what it would be offered for, and what works anyway. */
export const OFFERED: Record<AssetKind, string> = {
	get workflow() { return tip('Assets are offered in other workflows’ Add menus and as tools for agents. It runs and can be linked by dragging either way.'); },
	get behaviour() { return tip('Assets are offered where an agent’s behaviour is chosen.'); },
	get group() { return tip('Assets are offered in Add menus, this workflow’s and others’, and as tools for agents.'); },
	get agent() { return tip('Assets are offered as tools to other agents. It can be chatted with either way.'); },
	get dashboard() { return tip('Assets are offered for reuse, and to others when shared. It can be shown either way.'); },
	get layout() { return tip('Assets are offered in every dashboard’s Add menu, and to others when shared. It can be placed by dragging it either way.'); },
	get workspace() { return tip('Assets are shared with others in packages and asset libraries. + offers it either way.'); },
	skill: '',
	prompt: '',
	theme: '',
	font: '',
	image: ''
};

/** What a description does for each kind (the editors' own fields say the same). */
export const DESCRIBED: Record<AssetKind, string> = {
	get workflow() { return tip('What it does: shown in the Add menu, and read by models when it’s used as a tool.'); },
	get behaviour() { return tip('What it does: shown where an agent’s behaviour is chosen.'); },
	get group() { return tip('What it does: shown in the Add menu, and read by models when it’s used as a tool.'); },
	get agent() { return tip('What it’s for: shown in lists, and read by other agents when it’s offered as a tool.'); },
	get skill() { return tip('When to use it: an agent reads this to decide whether to load it.'); },
	get prompt() { return tip('What it’s for: shown in the Add menu and the Resource Manager.'); },
	get dashboard() { return tip('What it shows: in the dashboard browser and the Resource Manager.'); },
	get layout() { return tip('What it shows and does: in dashboards’ Add menus and the Resource Manager.'); },
	get workspace() { return tip('What it’s for: in Add Workspace and the Resource Manager.'); },
	get theme() { return tip('What it looks like, or is for: where themes are picked and in the Resource Manager.'); },
	get font() { return tip('What it looks like, or is for: in the Resource Manager.'); },
	get image() { return tip('What it shows: in the Resource Manager, and where pictures are picked.'); }
};

const cleared = () => tip('Stop offering it for reuse. It’s kept, with its catalogue.');

/** Mark as Asset, or Clear Asset while it is one; none for a kind that always is, or on a wall
    display, where what's offered for reuse isn't changed
    (docs/editors/dashboard/wall-display.md#editors-on-a-wall). With no target (nothing selected),
    Mark as Asset greyed. */
export function assetItems(target: AssetTarget | undefined, opts: { separator?: boolean } = {}): MenuButtonItem[] {
	if (onWall() || (target && (ALWAYS[target.kind] || NEVER[target.kind]))) return [];
	const separator = opts.separator;
	if (target?.asset) return [{ id: 'clear-asset', label: t('Clear Asset'), icon: 'lucide:bookmark-x', separator, disabled: target.readonly, description: cleared(), onclick: target.clear }];
	return [{ id: 'mark-asset', label: t('Mark as Asset'), icon: 'lucide:bookmark-plus', separator, disabled: !target || target.readonly, description: target ? OFFER[target.kind] : undefined, onclick: () => target?.mark() }];
}

/** Generate Preview's drawing of a group of an open workflow (`snapshot.ts`). */
function drawing(doc: GraphDoc, id: string): () => Promise<Blob | null> {
	return () => {
		doc.liveGroup(id);
		return snapshotGroup(doc.editorFor(id));
	};
}

export function resourceTarget(r: Resource): AssetTarget {
	return {
		kind: r.kind,
		asset: r.asset,
		readonly: r.locked || !!r.library,
		meta: resourceMeta(r),
		mark: () => markAsset(r),
		clear: () => clearResourceAsset(r),
		change: (c) => changeAssetMeta(r, c),
		name: r.name,
		icon: r.icon,
		library: r.library?.id,
		...(r.workflow?.open ? { generate: drawing(r.workflow.open.doc, r.workflow.group) } : {}),
		...(r.workspace && !r.library ? { generate: () => snapshotWorkspace(r.workspace!), drawn: tip('Generate Preview: draw its areas, or its windows and notes, as its picture') } : {}),
		...(r.kind !== 'image' && !r.library ? { describe: { key: r.key, name: r.name, draft: r.workflow?.open ? () => r.workflow?.open?.toDocument() : undefined } } : {})
	};
}

/** The group a node editor shows (at the top level, the whole workflow), or `id`, the group of
    an instance right-clicked on its canvas. An edit of the open document, so it fills in
    Preferences' defaults itself (docs/library/assets.md#defaults). With its workflow, Draft
    Description reads the open document, unsaved changes and all. */
export function groupTarget(ed: GraphEditor, id = ed.groupId, wf?: Workflow): AssetTarget {
	const def = ed.groups[id];
	const root = id === ed.doc.rootId;
	return {
		kind: !root ? 'group' : def?.usage === 'behaviour' ? 'behaviour' : 'workflow',
		asset: !!def?.asset,
		readonly: ed.readonly,
		meta: def?.asset ?? {},
		mark: () => void assetDefaults().then((meta) => ed.setAsset(id, meta)),
		clear: () => ed.setAsset(id, null),
		change: (c) => ed.setAsset(id, { ...ed.groups[id]?.asset, ...c }),
		name: root ? (wf?.name ?? def?.name) : def?.name,
		generate: drawing(ed.doc, id),
		...(wf ? { describe: { key: `${LINK_PREFIX}${wf.id}:${id}`, name: root ? wf.name : (def?.name ?? ''), draft: () => wf.toDocument() } } : {})
	};
}

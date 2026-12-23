/* The workflow document as saved (docs/graph/model.md#workflow-document), and what the engine
   lists of saved workflows and assets. Mirrors engine/jig/document.py; re-exported from
   `types.ts`. */

import type { GroupInterface, Item, NodeUI } from './types.ts';
import type { EngineMessage } from '#lib/app/errors.ts';
import type { Stroke } from '#lib/app/annotate/strokes.ts';


export interface DocNode {
	id: string;
	type: string;
	position: [number, number];
	values: Record<string, unknown>;
	properties: Record<string, string>;
	ui: NodeUI;
	items?: Record<string, Item[]>;
	group?: string | null;
	/** A zone's Input only: its Output's id (docs/graph/zones/README.md). */
	pair?: string | null;
	mute?: boolean;
	parent?: string | null;
}

export interface DocLink {
	id: string;
	from: [string, string];
	to: [string, string];
	/** Place among the links into a multi-input socket, from 0. */
	order?: number;
}

/** A group marked as an asset, and its metadata (docs/library/assets.md). The asset's name is the
    group's (the workflow's, for the root). */
export interface AssetMeta {
	/** Catalogue id; unknown or missing means Unassigned. */
	catalogue?: string | null;
	description?: string;
	author?: string;
	licence?: string;
	copyright?: string;
	tags?: string[];
	/** Its preview picture's name (docs/library/assets.md#previews), served from
	    `/api/previews/`; empty or missing shows its kind's icon. */
	preview?: string;
}

/** Where a linked definition comes from (docs/graph/groups.md#linked-workflows): a group of
    another saved workflow, or a prompt asset (docs/ai/prompts.md). */
export interface LinkRef {
	workflow?: string;
	group?: string;
	prompt?: string;
	/** The asset library it's in (docs/library/assets.md#asset-libraries); none for this install. */
	library?: string;
}

export interface DocGroup {
	name: string;
	interface: GroupInterface;
	nodes: DocNode[];
	links: DocLink[];
	asset?: AssetMeta | null;
	/** The icon its instances show in their headers (an Iconify name); unset is the group icon. */
	icon?: string | null;
	/** Its colour: `primary`, `accent` or `#rrggbb`; unset draws it as the header's text. */
	icon_colour?: string | null;
	/** A linked definition: its contents come from `link`'s saved workflow or prompt. Saved with no
	    nodes or links, and the name and interface last seen. */
	link?: LinkRef | null;
	/** What the workflow is for, as Blender's node-group usages: `behaviour` makes it a
	    behaviour, with Agent Input and Agent Output (docs/ai/agents/behaviours.md). Unset is
	    `workflow`. */
	usage?: 'workflow' | 'behaviour';
	/** Marks drawn with the Annotate tool over its nodes, in the document's units
	    (docs/editors/annotations.md#in-the-node-editor): layout only, never run. Saved only when
	    there are any. */
	annotations?: Stroke[];
}

export interface WorkflowDoc {
	format: 'jig.workflow';
	/** The engine's latest format (registry.workflowVersion): what the editor holds is always that. */
	version: number;
	id: string;
	name: string;
	root: string;
	groups: Record<string, DocGroup>;
	/** Nothing changes it until the user unlocks it (docs/graph/model.md#locked-workflows). */
	locked?: boolean;
	/** Its catalogue while the root isn't an asset (docs/library/assets.md#catalogues). */
	catalogue?: string;
	/** Only as the engine gives it: what a save expects it still to be (./workflow/saving.ts). */
	revision?: string;
}

/** An asset in the saved workflows, from GET /api/assets. */
export interface AssetSummary extends AssetMeta {
	/** The link key that uses it: `lib:<workflow>:<group>`. */
	key: string;
	/** Later also prompts, skills and the like. */
	type: 'workflow';
	name: string;
	workflow: { id: string; name: string };
	group: string;
	/** The whole workflow (its root group), not a group inside it. */
	root: boolean;
	interface: GroupInterface;
	updated: string;
	/** Workflows it links from, directly or not: adding it to one of them would be a cycle. */
	uses: string[];
	/** Its workflow is locked (docs/graph/model.md#locked-workflows). */
	locked?: boolean;
	/** `behaviour` for a behaviour, offered where an agent's behaviour is picked. */
	usage?: 'workflow' | 'behaviour';
	/** One of JIG's own, shipped with it: a workflow picker groups them apart. */
	shipped?: boolean;
}

/** A catalogue: a folder in the asset tree, named by its path ("Text/Summaries"). */
export interface Catalogue {
	id: string;
	path: string;
}

export interface WorkflowSummary {
	id: string;
	name: string;
	updated: string;
	locked?: boolean;
	/** A default JIG ships (docs/library/sharing/defaults.md), and whether it's been
	    changed. */
	default?: 'unchanged' | 'changed';
	/** What its root is for: a behaviour or an ordinary one. */
	usage?: 'workflow' | 'behaviour';
	/** Its root is an asset. */
	asset?: boolean;
	/** Its catalogue, asset or not (docs/library/assets.md#catalogues). */
	catalogue?: string | null;
	description?: string;
	/** Its root asset's preview picture, if it has one. */
	preview?: string;
}

/** A compile or validation problem reported by the engine. */
export interface Issue {
	message: string;
	/** The message, to show it translated (`issueText`). */
	said?: EngineMessage;
	severity: 'error' | 'warning';
	group?: string;
	node?: string;
	path?: string;
	socket?: string;
}

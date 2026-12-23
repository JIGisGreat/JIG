/* What + offers (docs/editors/window/workspaces.md#workspaces): the saved workspaces
   (docs/editors/window/workspaces.md#saved-workspaces), tiled or canvases, as the engine serves
   them (`/api/workspaces`), the ones JIG ships among them as workspace assets. */

import { onDataChange } from '../engine.svelte.ts';
import type { AssetMeta } from '#lib/graph/types.ts';
import type { AreaTree, Canvas } from '../layout.svelte.ts';
import { area, split } from './tree.svelte.ts';

/** A workspace to add: a saved one, or the stand-in while the engine is away. */
export interface WorkspaceTemplate {
	id: string;
	name: string;
	icon?: string | null;
	icon_colour?: string | null;
	root?: AreaTree;
	canvas?: Canvas;
	/** `workspace:<id>` for a saved one. */
	key?: string;
}

/** A saved workspace (`workspace:<id>`, docs/library/assets.md#kinds): a copy of one of the
    window's, filed in a catalogue, and an asset while `asset` holds its metadata. */
export interface SavedWorkspace extends WorkspaceTemplate {
	key: string;
	catalogue: string | null;
	description: string;
	asset: AssetMeta | null;
	updated: string;
}

/** Loaded from the engine; this one is only for when it's away. */
export const templates = $state<{ list: WorkspaceTemplate[] }>({
	list: [{ id: 'fallback', name: 'Layout', root: split('column', 0.78, area('node'), area('info')) }]
});

export async function loadTemplates(): Promise<void> {
	try {
		const res = await fetch('/api/workspaces');
		if (res.ok) {
			const list = (await res.json()).workspaces as WorkspaceTemplate[];
			if (list.length) templates.list = list;
		}
	} catch {
		/* the engine is away: keep what we have */
	}
}

/** The saved workspaces, imported ones too, as + and the Resource Manager list them. */
export const savedWorkspaces = (): SavedWorkspace[] => templates.list.filter((w): w is SavedWorkspace => !!w.key);

// Workspaces saved, changed or imported anywhere join the menu.
onDataChange((c) => {
	if (c.what === 'workspaces' || c.what === '*') void loadTemplates();
});

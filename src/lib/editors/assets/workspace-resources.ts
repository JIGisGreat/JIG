/* Saved workspaces as resources (docs/editors/resource-manager.md, docs/library/assets.md#kinds):
   tiled ones and canvases, asset or not, from the list + offers (`savedWorkspaces`). Dragged onto
   the workspace tabs, or opened, one is added as a tab. */

import type { SavedWorkspace } from '#lib/app/layout.svelte.ts';
import { kindOf } from '#lib/app/kinds.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import type { Resource } from './resources.svelte.ts';

export function workspaceResource(w: SavedWorkspace): Resource {
	const n = w.canvas?.windows.length ?? 0;
	return {
		key: w.key,
		kind: 'workspace',
		name: w.name,
		catalogue: w.catalogue ?? null,
		description: w.description ?? '',
		asset: !!w.asset,
		icon: w.icon || (w.canvas ? 'lucide:frame' : kindOf('workspace').icon),
		sub: w.canvas ? t(['Canvas · {n} window', 'Canvas · {n} windows'], { n }) : t('Workspace'),
		tags: w.asset?.tags ?? [],
		author: w.asset?.author ?? '',
		preview: w.asset?.preview || undefined,
		updated: w.updated ?? '',
		workspace: w
	};
}

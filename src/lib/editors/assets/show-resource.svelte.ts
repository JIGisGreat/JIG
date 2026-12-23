/* A resource shown from elsewhere, selected in a Resource Manager
   (docs/editors/window/commands.md#command-palette): a font, which has no editor of its own. */

import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { ALL } from './library.svelte.ts';
import { resourceSpace } from './resource-view.svelte.ts';

/** The key each Resource Manager is to scroll to once it's listed, by its area's id. */
export const revealing = $state<Record<string, string>>({});

/** Select `key` in this workspace's Resource Manager, or one opened as Preferences › Interface
    says, with its sidebar open, and everything shown that could hide it: every kind and
    catalogue, this install's, no search or filter. */
export async function showResource(key: string): Promise<void> {
	const area = await editorArea('assets');
	if (!area) return;
	const s = resourceSpace(area);
	const kind = key.slice(0, key.indexOf(':'));
	Object.assign(s, { kind: 'all', catalogue: ALL, collection: null, library: '', query: '', assets: 'all', unused: false });
	s.kinds_hidden = s.kinds_hidden?.filter((k) => k !== kind);
	Object.assign(s, { selected: [key], sidebar: true });
	revealing[area.id] = key;
}

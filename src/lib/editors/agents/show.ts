/* The Agents, Skills and Prompts editors' area state, and showing an agent, skill or prompt in
   them from other editors (the Resource Manager's Open, a chat's Edit Agent, a skill's users, a
   linked prompt's Open). */

import { space, type AreaLeaf, type EditorType } from '#lib/app/layout.svelte.ts';
import { editorAreas } from '#lib/app/open-editor.svelte.ts';
import type { FolderSpace } from '#lib/editors/assets/folders.ts';

/** With its folders (`FolderTree.svelte`). */
export interface ListSpace extends FolderSpace, Record<string, unknown> {
	query: string;
	/** The agent's, skill's or prompt's key: the one shown. */
	selected: string | null;
	/** Everything selected, while it holds the one shown (`Picking`, app/picking.svelte.ts). */
	picked?: string[];
	/** The list (T) and the sidebar (N). */
	list: boolean;
	sidebar: boolean;
}

const init = (): ListSpace => ({ query: '', selected: null, list: true, sidebar: true, open: [], folder: null, all_folders: false });

export const agentsSpace = (area: AreaLeaf) => space<ListSpace>(area, 'agents', init);
export const skillsSpace = (area: AreaLeaf) => space<ListSpace>(area, 'skills', init);
export const promptsSpace = (area: AreaLeaf) => space<ListSpace>(area, 'prompts', init);

/** One of the three lists' state, for what they share (`FolderTree.svelte`). */
export type ListType = 'agents' | 'skills' | 'prompts';
export const listSpace = (area: AreaLeaf, type: ListType) => space<ListSpace>(area, type, init);

/** Select it in every editor of the type in this workspace, or in one opened as Preferences ›
    Interface says when there's none (docs/editors/window/editor-types.md#opening-editors). */
async function show(type: EditorType, key: string): Promise<void> {
	for (const a of await editorAreas(type)) {
		const s = space<ListSpace>(a, type, init);
		s.selected = key;
		s.folder = null;
	}
}

export const showAgent = (key: string) => show('agents', key);
export const showSkill = (key: string) => show('skills', key);
export const showPrompt = (key: string) => show('prompts', key);

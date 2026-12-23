/* The editor types in related groups, in the order menus list them: Add Workspace's Editor tab
   (docs/editors/window/workspaces.md#workspaces) and an area's Editor Type menu (#area-header),
   both built by `editorMenu`. Every editor an area can show has a group, which the type below makes
   sure of. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { EDITORS, type EditorInfo } from './editors.ts';
import type { EditorType } from './layout.svelte.ts';

export type EditorGroupId = 'build' | 'ai' | 'organize' | 'data' | 'media' | 'system';

/** The groups' titles, in their order. */
const GROUPS: { id: EditorGroupId; label: () => string }[] = [
	{ id: 'build', label: () => t('Build') },
	{ id: 'ai', label: () => t('AI') },
	{ id: 'organize', label: () => t('Organize') },
	{ id: 'data', label: () => t('Data') },
	{ id: 'media', label: () => t('Media') },
	{ id: 'system', label: () => t('System') }
];

/** Each editor's group, in the order it's listed in it. A canvas's own kind is no area's. */
const GROUP_OF: Record<Exclude<EditorType, 'canvas'>, EditorGroupId> = {
	node: 'build', layout: 'build', widgetview: 'build', dashboard: 'build', theme: 'build', sites: 'build',
	chats: 'ai', chat: 'ai', agents: 'ai', skills: 'ai', prompts: 'ai',
	tasks: 'organize', task: 'organize', calendar: 'organize', event: 'organize', contacts: 'organize', contact: 'organize', mail: 'organize', automations: 'organize',
	assets: 'data', files: 'data', database: 'data', spreadsheet: 'data', text: 'data', document: 'data',
	image: 'media', video: 'media', sequencer: 'media', timeline: 'media', view3d: 'media',
	info: 'system', preferences: 'system', docs: 'system', terminal: 'system', containers: 'system'
};

/** The group an area's editor type is listed in. */
export const editorGroupOf = (type: Exclude<EditorType, 'canvas'>): EditorGroupId => GROUP_OF[type];

/** Each group's colour, a palette's: what a saved workspace's preview draws its editors in
    (docs/library/assets.md#previews), as a node's header is its category's. */
const COLOUR_OF: Record<EditorGroupId, string> = {
	build: 'var(--primitive-purple-600)',
	ai: 'var(--primitive-teal-600)',
	organize: 'var(--primitive-amber-600)',
	data: 'var(--primitive-blue-600)',
	media: 'var(--primitive-pink-700)',
	system: 'var(--primitive-slate-600)'
};

/** An editor type's colour, its group's, as CSS. */
export const editorColour = (type: EditorType): string => (type === 'canvas' ? COLOUR_OF.system : COLOUR_OF[GROUP_OF[type]] ?? COLOUR_OF.system);

export interface EditorGroup {
	id: EditorGroupId;
	label: string;
	editors: EditorInfo[];
}

/** The groups, each with the editors offered in order: a retired one keeps its group for its
    colour, but isn't listed. */
export function editorGroups(): EditorGroup[] {
	const types = (Object.keys(GROUP_OF) as Exclude<EditorType, 'canvas'>[]).filter((type) => !EDITORS[type].retired);
	return GROUPS.map((g) => ({ id: g.id, label: g.label(), editors: types.filter((type) => GROUP_OF[type] === g.id).map((type) => EDITORS[type]) }));
}

/** The groups as a mega menu's submenus, each editor described by its `about`; picking one calls
    `pick`, and `current` is checked. */
export function editorMenu(pick: (editor: EditorInfo) => void, current?: EditorType): MenuButtonItem[] {
	return editorGroups().map((g) => ({
		id: `group:${g.id}`,
		label: g.label,
		children: g.editors.map((e) => ({ id: e.type, label: e.label, icon: e.icon, description: e.about, checked: current ? e.type === current : undefined, onclick: () => pick(e) }))
	}));
}

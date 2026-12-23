/* The asset libraries' assets as the Resource Manager lists them (docs/library/assets.md#asset-libraries),
   and which library it shows: This Install (its own resources), All, or one library. What's in a
   library is read only: it's appended or linked, never changed. A library's catalogues aren't
   this install's, so one is filed here under the catalogue with the same path, if there is one. */

import { kindOf } from '#lib/app/kinds.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { workflowIcon } from '#lib/graph/icons.ts';
import { assetLibraries, libraryNamed, type LibraryItem } from './asset-libraries.svelte.ts';
import { library } from './library.svelte.ts';
import { allResources, type Resource, type ResourceKind } from './resources.svelte.ts';

/** The Resource Manager's library choice: this install's own, every library's too, or one's. */
export const THIS_INSTALL = '';
export const ALL_LIBRARIES = '*';

const KIND: Record<LibraryItem['type'], string> = {
	workflow: 'workflow',
	prompt: 'prompt',
	skill: 'skill',
	agent: 'agent',
	dashboard: 'dashboard',
	layout: 'layout',
	workspace: 'workspace'
};

/** An asset in a library as a resource. */
export function libraryResource(item: LibraryItem, paths: Map<string, string>): Resource {
	const lib = libraryNamed(item.library);
	const kind = (item.usage === 'behaviour' ? 'behaviour' : item.type) as ResourceKind;
	const what = kind === 'behaviour' ? t('Behaviour') : item.workflow && !item.root ? t('Group in {name}', { name: item.workflow.name }) : kindOf(KIND[item.type]).label;
	return {
		key: item.key,
		kind,
		name: item.name,
		catalogue: paths.get(item.catalogue_path) ?? null,
		description: item.description,
		asset: true,
		icon: item.type === 'workflow' ? workflowIcon({ usage: item.usage, root: item.root }) : item.icon || kindOf(KIND[item.type]).icon,
		sub: t('{what} · {library}', { what, library: lib?.name ?? item.library }),
		tags: item.tags,
		author: item.author,
		preview: item.preview || undefined,
		updated: '',
		library: { id: item.library, name: lib?.name ?? item.library },
		item
	};
}

/** What the Resource Manager lists for its library choice. */
export function resourcesIn(choice: string | undefined): Resource[] {
	const own = choice === THIS_INSTALL || choice === undefined || choice === ALL_LIBRARIES ? allResources() : [];
	if (choice === THIS_INSTALL || choice === undefined) return own;
	const paths = new Map(library.catalogues.map((c) => [c.path, c.id]));
	const items = assetLibraries.items.filter((i) => choice === ALL_LIBRARIES || i.library === choice);
	return [...own, ...items.map((i) => libraryResource(i, paths))].sort((a, b) => a.name.localeCompare(b.name));
}

/** The libraries to choose from, for the header's dropdown. */
export const libraryChoices = () => [
	{ value: THIS_INSTALL, label: t('This Install') },
	{ value: ALL_LIBRARIES, label: t('All Libraries') },
	...assetLibraries.list.map((l) => ({ value: l.id, label: l.builtin ? t('Essentials') : l.name }))
];

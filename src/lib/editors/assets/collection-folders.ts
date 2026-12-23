/* The folders the Resource Manager lists above its resources (`CollectionFolders.svelte`): the
   collections inside the collection shown, or, outside a project with nothing chosen, the
   projects. Called inside a `$derived`, so it follows what it reads. */

import { place, type ProjectInfo } from '#lib/app/project.svelte.ts';
import { matches } from '#lib/utils/search.ts';
import { ALL } from './library.svelte.ts';
import type { ResourceView } from './resource-view.svelte.ts';

const byName = (a: ProjectInfo, b: ProjectInfo) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' });

export function foldersIn(rv: ResourceView): ProjectInfo[] {
	const { space, collection } = rv;
	const list = collection
		? place.collections.filter((c) => c.parents?.includes(collection.key))
		: !place.project && space.catalogue === ALL && (space.kind ?? 'all') === 'all' ? place.projects : [];
	return list.filter((c) => matches(space.query, c.name)).sort(byName);
}

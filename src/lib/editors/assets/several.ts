/* What the Resource Manager does to several resources selected (docs/editors/resource-manager.md#resources),
   and the Agents, Skills and Prompts lists too (`listSeveral`, where catalogues are folders):
   each action on those it can be done to, one undo step (`history.together`). Filing is here
   for one too: Move to Catalogue's choices and a drop on a catalogue. */

import { history } from '#lib/app/undo.svelte.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { askShare } from '#lib/app/exports.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { deleteAgent } from '#lib/editors/chat/agents.svelte.ts';
import { deleteDashboard } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { deleteLayout } from '#lib/editors/layout/layouts.svelte.ts';
import { askInUse, clearing } from '#lib/editors/sites/site-uses.ts';
import { deleteSaved } from '#lib/app/saved-workspaces.svelte.ts';
import { deleteTheme } from '#lib/editors/theme/themes.svelte.ts';
import { deleteFont } from '#lib/editors/theme/fonts.svelte.ts';
import { deleteWorkflow } from '#lib/graph/show-workflow.ts';
import { ALWAYS, NEVER } from './asset-target.ts';
import { deleteImage } from './images.svelte.ts';
import { deletePrompt, deleteSkill, library } from './library.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { allResources, clearResourceAsset, deleteLabel, deleteWhyNot, markAsset, setCatalogue, usage, type Resource } from './resources.svelte.ts';

/** How a list names what's done: the Resource Manager's catalogues, or a list's folders, and
    deleting several of what it holds ("Delete 3 Prompts"), in the language shown. */
export interface SeveralWords {
	folders?: boolean;
	deleting?: (n: number) => string;
}

/** Deleting several resources, as the Resource Manager names it. */
const deletingResources = (n: number) => t(['Delete {n} Resource', 'Delete {n} Resources'], { n });

/** It can be filed in a catalogue: a group inside a workflow only as an asset. */
export const canFile = (r: Resource) => (!r.workflow || r.workflow.root || r.asset) && !r.locked;

/** File them all in a catalogue (null: Unassigned), one undo step. */
export function moveResources(rs: Resource[], catalogue: string | null): Promise<void> {
	return history.together(t('Move to Catalogue'), () => Promise.all(rs.map((r) => setCatalogue(r, catalogue))));
}

/** Move to Catalogue's choices, each checked while all of them are in it; `known` are the
    catalogues that exist. */
export function catalogueItems(rs: Resource[], known: Set<string>, words: SeveralWords = {}): MenuButtonItem[] {
	const cats = [...library.catalogues].sort((x, y) => x.path.localeCompare(y.path));
	return [
		{ id: 'cat:', label: words.folders ? t('No Folder') : t('Unassigned'), checked: rs.every((r) => !r.catalogue || !known.has(r.catalogue)), onclick: () => void moveResources(rs, null) },
		...cats.map((c, i) => ({ id: `cat:${c.id}`, label: c.path.replaceAll('/', ' › '), checked: rs.every((r) => r.catalogue === c.id), separator: i === 0, onclick: () => void moveResources(rs, c.id) }))
	];
}

/** Delete one without asking: the editor has asked. A layout or theme waits for `first`, its
    uses taken out of what uses it (`sites/site-uses.ts`). */
export async function removeResource(r: Resource, first?: Promise<unknown>): Promise<void> {
	if (r.workflow) await deleteWorkflow(r.workflow.id);
	else if (r.agent) await deleteAgent(r.agent);
	else if (r.dashboard) await deleteDashboard(r.dashboard, true);
	else if (r.layout) await deleteLayout(r.layout, undefined, first);
	else if (r.workspace) await deleteSaved(r.workspace);
	else if (r.theme) await deleteTheme(r.theme, first);
	else if (r.font) await deleteFont(r.font);
	else if (r.skill) await deleteSkill(r.skill);
	else if (r.prompt) await deletePrompt(r.prompt);
	else if (r.image) await deleteImage(r.image);
}

/** Delete several, once asked, one undo step for those that have one, named for what they are
    ("Delete 3 Agents"). */
export async function deleteResources(rs: Resource[], deleting = deletingResources): Promise<void> {
	// What a site uses is asked about by name, and taken out of it in the same step.
	const uses = await askInUse(rs.map((r) => r.key), rs.length === 1 ? rs[0].name : undefined);
	if (!uses) return;
	return history.together(deleting(rs.length), () => {
		const first = clearing(uses);
		return Promise.all([first, ...rs.map((r) => removeResource(r, first))]);
	});
}

/** What asking to delete several says: what uses them, and what can't be undone. */
export function deletingSays(rs: Resource[]): string {
	const used = rs.filter((r) => usage.users[r.key]?.length).length;
	const files = rs.some((r) => r.skill || r.prompt);
	return [
		used ? tip(['One is used: what uses it shows it as missing until it’s back.', '{n} are used: what uses them shows them as missing until they’re back.'], { n: used }) : '',
		files ? tip('The files of skills and prompts go, which can’t be undone; the rest can.') : tip('Undo brings them back.')
	].filter(Boolean).join(' ');
}

/** What asking to delete an image says: the workflows naming it find it missing once it's gone
    from the cache (docs/graph/images/image-values.md#images-as-resources). */
export function imageDeleteSays(r: Resource): string {
	const used = usage.users[r.key]?.length ?? 0;
	const rest = tip('What it was picked for elsewhere keeps its own copy. Undo brings it back.');
	if (!used) return rest;
	return `${tip(['One workflow names it, and will find it missing.', '{n} workflows name it, and will find it missing.'], { n: used })} ${rest}`;
}

/** What can be done to several at once. `remove` asks before deleting those given. */
export function severalItems(rs: Resource[], known: Set<string>, remove: (rs: Resource[]) => void, words: SeveralWords = {}): MenuButtonItem[] {
	const fileable = rs.filter(canFile);
	const markable = rs.filter((r) => !ALWAYS[r.kind] && !NEVER[r.kind] && !r.locked);
	const unmarked = markable.filter((r) => !r.asset);
	const marked = markable.filter((r) => r.asset);
	const assets = rs.filter((r) => r.asset);
	const deletable = rs.filter((r) => !deleteWhyNot(r));
	const of = (some: Resource[]) => (some.length < rs.length ? tip('{n} of the {all}', { n: some.length, all: rs.length }) : tip('All {all}', { all: rs.length }));
	const deleting = words.deleting ?? deletingResources;
	return [
		{ id: 'move', label: words.folders ? t('Move to Folder') : t('Move to Catalogue'), icon: 'lucide:folder-input', disabled: !fileable.length, description: fileable.length ? of(fileable) : tip('None of them can be filed here'), children: catalogueItems(fileable, known, words) },
		{ id: 'mark-asset', label: t('Mark as Asset'), icon: 'lucide:bookmark-plus', separator: true, disabled: !unmarked.length, description: unmarked.length ? tip('{some}: those not assets yet', { some: of(unmarked) }) : tip('They’re all assets already'), onclick: () => void history.together(t('Mark as Asset'), () => Promise.all(unmarked.map(markAsset))) },
		{ id: 'clear-asset', label: t('Clear Asset'), icon: 'lucide:bookmark-x', disabled: !marked.length, description: marked.length ? tip('{some}: those that are assets', { some: of(marked) }) : tip('None of them can be cleared'), onclick: () => void history.together(t('Clear Asset'), () => Promise.all(marked.map(clearResourceAsset))) },
		{ id: 'share', label: t('Share…'), icon: 'lucide:package', disabled: !assets.length, description: assets.length ? tip('{some}: the assets, as a shared package', { some: of(assets) }) : tip('Mark them as assets first: sharing is for assets'), onclick: () => askShare(assets.map((r) => r.key)) },
		{ id: 'delete', label: deletable.length === 1 ? deleteLabel(deletable[0]) : deleting(deletable.length), icon: 'lucide:trash-2', separator: true, disabled: !deletable.length, description: deletable.length < rs.length ? tip('{some}: groups and locked workflows aren’t deleted here', { some: of(deletable) }) : undefined, onclick: () => remove(deletable) }
	];
}

/** The resources of these keys, in their order. */
export function resourcesOf(keys: string[]): Resource[] {
	const by = new Map(allResources().map((r) => [r.key, r]));
	return keys.flatMap((k) => by.get(k) ?? []);
}

/** What an Agents, Skills or Prompts list offers for several selected: the Resource Manager's
    actions, catalogues named as folders, with Add to and Remove from. */
export function listSeveral(keys: string[], deleting: (n: number) => string, remove: (rs: Resource[]) => void): MenuButtonItem[] {
	return [...severalItems(resourcesOf(keys), new Set(library.catalogues.map((c) => c.id)), remove, { folders: true, deleting }), ...collectionItems(keys, [])];
}

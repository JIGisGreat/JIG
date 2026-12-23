/* Changing resources (./resources.svelte.ts): filing, marking and clearing assets, their metadata
   and renaming, each kind through its own store, so each is that kind's undo step. Filing and
   marking resolve once theirs is pushed, so a change to several makes one with
   `history.together`. */

import { findDraft } from '#lib/app/drafts.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import type { AssetMeta } from '#lib/graph/types.ts';
import { api, findOpen, refreshSaved } from '#lib/graph/workflow.svelte.ts';
import { updateAgent } from '#lib/editors/chat/agents.svelte.ts';
import { updateDashboard } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { updateLayout } from '#lib/editors/layout/layouts.svelte.ts';
import { renameSaved, updateSaved } from '#lib/app/saved-workspaces.svelte.ts';
import { updateTheme } from '#lib/editors/theme/themes.svelte.ts';
import { updateFont } from '#lib/editors/theme/fonts.svelte.ts';
import { updateImage } from './images.svelte.ts';
import {
	assetDefaults, clearAsset, refreshLibrary, renameAsset, updateAsset, updatePrompt, updateSkill, type PromptAsset, type SkillAsset
} from './library.svelte.ts';
import { allResources, type Resource } from './resources.svelte.ts';

async function putCatalogue(key: string, catalogue: string | null): Promise<void> {
	await api('/api/resources/catalogue', { method: 'PUT', body: JSON.stringify({ key, catalogue }) });
	await refreshSaved();
}

/** File a resource in a catalogue (null: Unassigned), asset or not. An undo step, pushed when
    it's done. */
export async function setCatalogue(r: Resource, catalogue: string | null): Promise<void> {
	if ((r.catalogue ?? null) === catalogue) return;
	if (r.agent) return void (await updateAgent(r.agent, { catalogue }, t('Move to Catalogue')));
	if (r.dashboard) return void (await updateDashboard(r.dashboard, { catalogue }, t('Move to Catalogue')));
	if (r.layout) return void (await updateLayout(r.layout, { catalogue }, t('Move to Catalogue')));
	if (r.workspace) return updateSaved(r.workspace, { catalogue }, t('Move to Catalogue'));
	if (r.theme) return void (await updateTheme(r.theme, { catalogue }, t('Move to Catalogue')));
	if (r.font) return void (await updateFont(r.font, { catalogue }, t('Move to Catalogue')));
	if (r.skill) return void (await updateSkill(r.skill, { catalogue }));
	if (r.prompt) return void (await updatePrompt(r.prompt, { catalogue }, t('Move to Catalogue')));
	if (r.image) return updateImage(r.image, { catalogue }, t('Move to Catalogue'));
	if (r.libraryAsset) return updateAsset(r.libraryAsset, { catalogue });
	const w = r.workflow;
	if (!w) return;
	const wf = w.open ?? findOpen(w.id);
	// An open workflow's catalogue changes with it, as an undo step of its own edits.
	if (wf) {
		wf.doc.catalogue = catalogue;
		return;
	}
	const was = r.catalogue ?? null;
	const into = history.into;
	return putCatalogue(r.key, catalogue).then(
		() =>
			history.push({
				name: t('Move to Catalogue'),
				undo: () => putCatalogue(r.key, was),
				redo: () => putCatalogue(r.key, catalogue)
			}, into),
		(e) => report('error', rpt("Couldn't move “{name}”: {error}", { name: r.name, error: message(e) }))
	);
}

/** File a resource by key, as dropped on a folder. A prompt or skill with unsaved changes is
    where its draft puts it, and the move goes into the draft (`updatePrompt`). */
export function fileResource(key: string, catalogue: string | null): void {
	const r = allResources().find((x) => x.key === key);
	const draft = findDraft<{ catalogue?: string | null }>(key);
	if (r) void setCatalogue(draft?.dirty ? { ...r, catalogue: draft.doc.catalogue ?? null } : r, catalogue);
}

/** Blender's Mark as Asset: offer it for reuse. A workflow's catalogue moves into its metadata.
    Never on a wall display (docs/editors/dashboard/wall-display.md#editors-on-a-wall), nor clearing
    or changing one. */
export async function markAsset(r: Resource): Promise<void> {
	if (onWall()) return;
	if (r.agent) return void (await updateAgent(r.agent, { asset: true }, t('Mark as Asset')));
	if (r.dashboard) return void (await updateDashboard(r.dashboard, { asset: true }, t('Mark as Asset')));
	if (r.layout) return void (await updateLayout(r.layout, { asset: true }, t('Mark as Asset')));
	if (r.workspace) return r.asset ? undefined : updateSaved(r.workspace, { asset: true }, t('Mark as Asset'));
	const w = r.workflow;
	if (!w || r.asset) return;
	const wf = w.open ?? findOpen(w.id);
	if (wf) return wf.doc.editorFor(w.group).setAsset(w.group, await assetDefaults());
	const into = history.into;
	return api(`/api/workflows/${encodeURIComponent(w.id)}/groups/${encodeURIComponent(w.group)}`, {
		method: 'PATCH',
		body: JSON.stringify({ asset: {} })
	})
		.then(async () => {
			await Promise.all([refreshSaved(), refreshLibrary()]);
			history.push({
				name: t('Mark as Asset'),
				undo: async () => {
					await api(`/api/workflows/${encodeURIComponent(w.id)}/groups/${encodeURIComponent(w.group)}`, { method: 'PATCH', body: JSON.stringify({ asset: null }) });
				},
				redo: async () => {
					await api(`/api/workflows/${encodeURIComponent(w.id)}/groups/${encodeURIComponent(w.group)}`, { method: 'PATCH', body: JSON.stringify({ asset: {} }) });
				}
			}, into);
		})
		.catch((e) => report('error', rpt("Couldn't mark “{name}” as an asset: {error}", { name: r.name, error: message(e) })));
}

/** Blender's Clear Asset: it's kept, just no longer offered; its catalogue stays. */
export async function clearResourceAsset(r: Resource): Promise<void> {
	if (onWall()) return;
	if (r.agent) return void (await updateAgent(r.agent, { asset: false }, t('Clear Asset')));
	if (r.dashboard) return void (await updateDashboard(r.dashboard, { asset: false }, t('Clear Asset')));
	if (r.layout) return void (await updateLayout(r.layout, { asset: false }, t('Clear Asset')));
	if (r.workspace) return updateSaved(r.workspace, { asset: false }, t('Clear Asset'));
	if (r.libraryAsset) await clearAsset(r.libraryAsset);
}

/** Its asset metadata, wherever its kind keeps it. */
export function resourceMeta(r: Resource): AssetMeta {
	const own = r.libraryAsset ?? r.agent ?? r.dashboard ?? r.layout ?? r.workspace?.asset ?? r.theme ?? r.font ?? r.skill ?? r.prompt ?? r.item;
	return { catalogue: r.catalogue, description: r.description, tags: r.tags, author: r.author, licence: own?.licence ?? '', copyright: own?.copyright ?? '', preview: r.preview ?? '' };
}

/** Asset metadata changed from the fields: each kind keeps it in its own place. Resolves once
    the change is made, saved or not: one held as an open workflow's or a draft's unsaved change
    is saved with it. */
export function changeAssetMeta(r: Resource, change: Partial<AssetMeta>): Promise<unknown> {
	if (onWall()) return Promise.resolve();
	if (r.agent) return updateAgent(r.agent, change, t('Change Asset'));
	if (r.dashboard) return updateDashboard(r.dashboard, change, t('Change Asset'));
	if (r.layout) return updateLayout(r.layout, change, t('Change Asset'));
	if (r.workspace) return updateSaved(r.workspace, change, t('Change Asset'));
	if (r.theme) return updateTheme(r.theme, change, t('Change Asset'));
	if (r.font) return updateFont(r.font, change, t('Change Asset'));
	if (r.skill) return updateSkill(r.skill, change as Partial<SkillAsset>);
	if (r.prompt) return updatePrompt(r.prompt, change as Partial<PromptAsset>);
	if (r.image) return updateImage(r.image, { description: change.description ?? r.description }, t('Change Description'));
	if (r.libraryAsset) return updateAsset(r.libraryAsset, change);
	return Promise.resolve();
}

/** Which of a shared package's details `changeAssetMeta` keeps for a resource: an image only its
    description, and what it can't change none (docs/library/sharing/exporting.md#backups-and-shared-packages). */
export function detailsTaken(r: Resource): ('description' | 'author' | 'licence')[] {
	if (r.image) return ['description'];
	const kept = r.agent ?? r.dashboard ?? r.layout ?? r.workspace ?? r.theme ?? r.font ?? r.skill ?? r.prompt ?? r.libraryAsset;
	return kept ? ['description', 'author', 'licence'] : [];
}

export function renameResource(r: Resource, name: string): void {
	name = name.trim();
	if (!name || name === r.name) return;
	if (r.agent) return void updateAgent(r.agent, { name }, t('Rename Agent'));
	if (r.dashboard) return void updateDashboard(r.dashboard, { name }, t('Rename Dashboard'));
	if (r.layout) return void updateLayout(r.layout, { name }, t('Rename Widget'));
	if (r.workspace) return void renameSaved(r.workspace, name);
	if (r.theme) return void updateTheme(r.theme, { name }, t('Rename Theme'));
	if (r.font) return void updateFont(r.font, { name }, t('Rename Font'));
	if (r.skill) return void updateSkill(r.skill, { name });
	if (r.prompt) return void updatePrompt(r.prompt, { name }, t('Rename Prompt'));
	if (r.image) return void updateImage(r.image, { name }, t('Rename Image'));
	if (r.libraryAsset) return renameAsset(r.libraryAsset, name);
	const w = r.workflow;
	if (!w) return;
	const wf = w.open ?? findOpen(w.id);
	if (wf) {
		wf.name = name;
		return;
	}
	const path = `/api/workflows/${encodeURIComponent(w.id)}/groups/${encodeURIComponent(w.group)}`;
	const was = r.name;
	void api(path, { method: 'PATCH', body: JSON.stringify({ name }) })
		.then(async () => {
			await refreshSaved();
			history.push({
				name: t('Rename Workflow'),
				undo: async () => void (await api(path, { method: 'PATCH', body: JSON.stringify({ name: was }) })),
				redo: async () => void (await api(path, { method: 'PATCH', body: JSON.stringify({ name }) }))
			});
		})
		.catch((e) => report('error', rpt("Couldn't rename “{name}”: {error}", { name: was, error: message(e) })));
}

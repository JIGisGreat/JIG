/* Saved workspaces from the window (docs/editors/window/workspaces.md#saved-workspaces): Save
   Workspace…, a copy of a tab's workspace saved to the engine, which leaves its content view state
   out as an export does; Update Saved Workspace, the copy written again from the tab; a saved one's
   catalogue and asset metadata changed; one renamed or deleted; and one added as a tab. Each
   change is an undo step. The tab remembers the one it was saved as, or added from
   (`Workspace.saved`), and stops offering Update once that's deleted. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { engineCall } from './engine.svelte.ts';
import { history } from './undo.svelte.ts';
import { layout, loadTemplates, savedWorkspaces, type SavedWorkspace, type Workspace } from './layout.svelte.ts';
import { addWorkspace } from './layout/workspaces.svelte.ts';

const PREFIX = 'workspace:';
const idOf = (key: string) => key.slice(PREFIX.length);
const path = (key: string) => `/api/workspaces/${encodeURIComponent(idOf(key))}`;

/** A saved workspace dragged from the Resource Manager, by key: dropped on the tabs, it's
    added as one. */
export const WORKSPACE_DRAG_TYPE = 'application/x-jig-workspace';

/** The tab whose Save Workspace… dialog is open, or the saved workspace, by key, whose Rename
    dialog is (SaveWorkspaceDialog.svelte). */
export const savingWorkspace = $state<{ id: string | null; renaming: string | null }>({ id: null, renaming: null });

const find = (id: string) => layout.workspaces.find((w) => w.id === id);

/** A tab's workspace as the engine takes it: its name, icon and area tree or canvas, as JSON. */
function shape(ws: Workspace, name = ws.name): Record<string, unknown> {
	const layoutOf = ws.canvas ? { canvas: ws.canvas } : { root: ws.root };
	return JSON.parse(JSON.stringify({ name, icon: ws.icon ?? null, icon_colour: ws.icon_colour ?? null, ...layoutOf }));
}

/** The saved workspace a tab remembers, while it's still there. */
export function savedOf(ws: Workspace | undefined): SavedWorkspace | undefined {
	return ws?.saved ? savedWorkspaces().find((w) => w.key === ws.saved) : undefined;
}

/** Save Workspace: a copy of the tab's workspace saved under `name`, which the tab then
    remembers. Undo deletes the copy; redo makes it again under its id. */
export async function saveWorkspace(id: string, name: string): Promise<void> {
	const ws = find(id);
	if (!ws) return;
	const into = history.into;
	const body = shape(ws, name.trim() || ws.name);
	const was = ws.saved ?? null;
	const done = await engineCall<SavedWorkspace>('POST', '/api/workspaces', { workspace: body });
	if (!done) return;
	const remember = (key: string | null) => {
		const w = find(id);
		if (w) w.saved = key;
	};
	remember(done.key);
	await loadTemplates();
	history.push({
		name: t('Save Workspace'),
		undo: async () => {
			await engineCall('DELETE', path(done.key));
			remember(was);
		},
		redo: async () => {
			await engineCall('POST', '/api/workspaces', { workspace: body, id: done.id });
			remember(done.key);
		}
	}, into);
}

/** Update Saved Workspace: the saved one the tab remembers written again from it, its name,
    catalogue and asset metadata kept. Undo writes back what it was. */
export async function updateSavedWorkspace(id: string): Promise<void> {
	const ws = find(id);
	if (!ws?.saved) return;
	const into = history.into;
	const key = ws.saved;
	const before = await engineCall<SavedWorkspace>('GET', path(key));
	if (!before) return;
	const body = shape(ws);
	if (!(await engineCall('PUT', path(key), { workspace: body }))) return;
	await loadTemplates();
	history.push({
		name: t('Update Saved Workspace'),
		undo: async () => void (await engineCall('PUT', path(key), { workspace: before })),
		redo: async () => void (await engineCall('PUT', path(key), { workspace: body }))
	}, into);
}

/** A saved workspace's catalogue, description or asset metadata changed (`asset`: true marks
    it, false clears it), as a layout's are. Resolves once its step is pushed. */
export async function updateSaved(w: SavedWorkspace, changes: Record<string, unknown>, name: string): Promise<void> {
	const into = history.into;
	const meta = (w.asset ?? {}) as Record<string, unknown>;
	const undo: Record<string, unknown> = {};
	for (const k of Object.keys(changes)) {
		if (k === 'asset') undo.asset = w.asset ?? false;
		else if (k === 'catalogue' || k === 'description' || k === 'name') undo[k] = w[k];
		else undo[k] = meta[k];
	}
	if (!(await engineCall('PATCH', path(w.key), changes))) return;
	await loadTemplates();
	history.push({
		name,
		undo: async () => void (await engineCall('PATCH', path(w.key), undo)),
		redo: async () => void (await engineCall('PATCH', path(w.key), changes))
	}, into);
}

/** Rename a saved workspace (a name that's taken gets `.001`); undo gives its name back. */
export async function renameSaved(w: SavedWorkspace, name: string): Promise<void> {
	name = name.trim();
	if (name && name !== w.name) await updateSaved(w, { name }, t('Rename Saved Workspace'));
}

/** Delete a saved workspace; the tabs made from it stay as they are. Undo makes it again from
    its document, under its id, so a tab that remembers it offers Update again. */
export async function deleteSaved(w: SavedWorkspace): Promise<boolean> {
	const into = history.into;
	const doc = await engineCall<Record<string, unknown>>('GET', path(w.key));
	if (!doc) return false;
	const { key: _key, updated: _updated, ...body } = doc;
	if (!(await engineCall('DELETE', path(w.key)))) return false;
	await loadTemplates();
	history.push({
		name: t('Delete Saved Workspace'),
		deletes: true,
		undo: async () => void (await engineCall('POST', '/api/workspaces', { workspace: body, id: idOf(w.key) })),
		redo: async () => void (await engineCall('DELETE', path(w.key)))
	}, into);
	return true;
}

/** What right-clicking a saved workspace in + offers: Rename… and Delete, each an undo step;
    `leave` closes the menu before Rename's dialog opens over it. */
export function savedRowItems(w: SavedWorkspace, leave?: () => void): MenuButtonItem[] {
	return [
		{ id: 'rename-saved', label: t('Rename…'), icon: 'lucide:pencil', description: tip('Rename the saved workspace; tabs added from it keep their names'), onclick: () => { leave?.(); savingWorkspace.renaming = w.key; } },
		{ id: 'delete-saved', label: t('Delete Saved Workspace'), icon: 'lucide:trash-2', separator: true, description: tip('Delete the saved copy; tabs added from it stay'), onclick: () => void deleteSaved(w) }
	];
}

/** A saved workspace added as a new tab, which remembers it, so Update Saved Workspace writes
    it again. View state, not an undo step, as + is. */
export function addSavedWorkspace(key: string): void {
	const w = savedWorkspaces().find((x) => x.key === key);
	if (!w) return;
	addWorkspace(w);
	const added = find(layout.active);
	if (added) added.saved = w.key;
}

/** Save Workspace… and, while the tab remembers one, Update Saved Workspace: a tab's
    right-click and a canvas's header menu. Home is the user's dashboard, never saved. */
export function savedWorkspaceItems(ws: Workspace, separator = false): MenuButtonItem[] {
	if (ws.home) return [];
	const saved = savedOf(ws);
	return [
		{ id: 'save-ws', label: t('Save Workspace…'), icon: 'lucide:save', separator, description: tip('Save a copy, offered by + and listed in the Resource Manager'), onclick: () => { savingWorkspace.id = ws.id; } },
		...(saved ? [{ id: 'update-ws', label: t('Update Saved Workspace'), icon: 'lucide:refresh-cw', description: tip('Write “{name}” again from this workspace', { name: saved.name }), onclick: () => void updateSavedWorkspace(ws.id) }] : [])
	];
}

/* The workspaces (../layout.svelte.ts): adding, copying, naming, deleting and moving their tabs,
   and Home, which is always first. */

import type { AreaTree, Canvas, EditorType, Workspace } from '../layout.svelte.ts';
import { activeWorkspace, layout } from './store.svelte.ts';
import { area, relabel, settleCanvasAreas, uid } from './tree.svelte.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { history } from '../undo.svelte.ts';

/** What a workspace is laid out as, tiled or a canvas, copied with new ids throughout. */
export function copyLayout(from: { root?: AreaTree; canvas?: Canvas }): { root: AreaTree } | { canvas: Canvas } {
	if (from.canvas) {
		const canvas = structuredClone($state.snapshot(from.canvas) as Canvas);
		for (const w of canvas.windows) {
			w.id = uid('cw');
			settleCanvasAreas(relabel(w.root));
		}
		for (const n of canvas.notes ?? []) n.id = uid('cn');
		if (canvas.area) canvas.area.id = uid('a');
		return { canvas };
	}
	return { root: settleCanvasAreas(relabel(structuredClone($state.snapshot(from.root ?? area('node')) as AreaTree))) };
}

/** A new workspace from a template (or an imported workspace), after the active one. */
export function addWorkspace(template: { name: string; icon?: string | null; icon_colour?: string | null; root?: AreaTree; canvas?: Canvas }): void {
	insert({ id: uid('w'), name: uniqueName(template.name), icon: template.icon ?? null, icon_colour: template.icon_colour ?? null, ...copyLayout(template) });
}

/** A workspace of one area showing an editor, named after it (E36). */
export function addEditorWorkspace(editor: { type: EditorType; label: string; icon: string }): void {
	insert({ id: uid('w'), name: uniqueName(editor.label), icon: editor.icon, root: area(editor.type) });
}

/** A copy of the active workspace. */
export function duplicateWorkspace(): void {
	const current = activeWorkspace();
	// A copy of Home is an ordinary workspace showing the same dashboard.
	if (current) insert({ id: uid('w'), name: uniqueName(current.home ? newName('Home') : current.name), icon: current.home ? 'lucide:house' : (current.icon ?? null), icon_colour: current.icon_colour ?? null, ...copyLayout(current) });
}

/** New workspaces go at the end, where + is (f8aa). */
export function insert(ws: Workspace): void {
	layout.workspaces.push(ws);
	layout.active = ws.id;
}

/** "Layout", "Layout.001", … as Blender names workspaces. */
export function uniqueName(base: string, except?: string): string {
	const taken = new Set(layout.workspaces.filter((w) => w.id !== except).map((w) => w.name));
	const stem = base.trim().replace(/\.\d{3}$/, '') || 'Workspace';
	if (!taken.has(stem)) return stem;
	for (let i = 1; ; i++) {
		const name = `${stem}.${String(i).padStart(3, '0')}`;
		if (!taken.has(name)) return name;
	}
}

export function renameWorkspace(id: string, name: string): void {
	const ws = layout.workspaces.find((w) => w.id === id);
	if (ws && !ws.home) ws.name = uniqueName(name, id);
}

/** A tab's icon and its colour, or none. Home keeps its house. */
export function setWorkspaceIcon(id: string, icon: string | null, colour: string | null = null): void {
	const ws = layout.workspaces.find((w) => w.id === id);
	if (!ws || ws.home) return;
	ws.icon = icon || null;
	ws.icon_colour = (icon && colour) || null;
}

/** Delete a workspace, as an undo step: undoing puts it back as it was (its areas, canvas notes
    and pictures), at the same place among the tabs, and shows it again if it was the one shown. */
export function deleteWorkspace(id: string): void {
	if (layout.workspaces.length < 2) return;
	const at = layout.workspaces.findIndex((w) => w.id === id);
	if (at < 0 || layout.workspaces[at].home) return;
	const was = structuredClone($state.snapshot(layout.workspaces[at])) as Workspace;
	const shown = layout.active === id;
	const remove = () => {
		const i = layout.workspaces.findIndex((w) => w.id === id);
		if (i < 0) return;
		layout.workspaces.splice(i, 1);
		if (layout.active === id) layout.active = layout.workspaces[Math.max(0, i - 1)].id;
	};
	remove();
	history.push({
		name: t('Delete Workspace'),
		deletes: true,
		undo: () => {
			if (layout.workspaces.some((w) => w.id === id)) return;
			layout.workspaces.splice(Math.min(at, layout.workspaces.length), 0, structuredClone(was));
			if (shown) layout.active = id;
		},
		redo: remove
	});
}

/** Move a workspace's tab. Home stays first. */
export function moveWorkspace(id: string, to: number): void {
	const at = layout.workspaces.findIndex((w) => w.id === id);
	if (at < 0 || layout.workspaces[at].home) return;
	const [ws] = layout.workspaces.splice(at, 1);
	const first = layout.workspaces[0]?.home ? 1 : 0;
	layout.workspaces.splice(Math.max(first, Math.min(to, layout.workspaces.length)), 0, ws);
}

/** Home first, made if the layout has none (a layout saved before Home, or a new install's,
    where it's the workspace shown). Exactly one, holding one Dashboard area. */
export function ensureHome(fresh: boolean): void {
	const found = layout.workspaces.filter((w) => w.home);
	for (const extra of found.slice(1)) delete extra.home;
	let home = found[0];
	if (!home) {
		home = { id: uid('w'), name: newName('Home'), home: true, root: area('dashboard') };
		layout.workspaces.unshift(home);
		if (fresh) layout.active = home.id;
	}
	home.name = 'Home';
	home.maximized = null;
	delete home.canvas;
	if (home.root?.kind !== 'area') home.root = area('dashboard');
	home.root.type = 'dashboard';
	delete home.root.back;
	const at = layout.workspaces.indexOf(home);
	if (at > 0) layout.workspaces.unshift(...layout.workspaces.splice(at, 1));
}

/** A workspace's name as it's shown: Home's in the language shown, being JIG's and not the
    user's to rename (docs/editors/dashboard/home.md); the rest as named. */
export function workspaceName(ws: Pick<Workspace, 'name' | 'home'>): string {
	return ws.home ? t('Home') : ws.name;
}

/** Ctrl+PageUp / Ctrl+PageDown. */
export function cycleWorkspace(by: 1 | -1): void {
	const n = layout.workspaces.length;
	const at = layout.workspaces.findIndex((w) => w.id === layout.active);
	layout.active = layout.workspaces[(at + by + n) % n].id;
}

/* Showing something in an editor the workspace may not have
   (docs/editors/window/editor-types.md#opening-editors). Opening a chat, a workflow, an agent or a
   text finds an area of the right type in the workspace; when there's none, Preferences › Interface
   › Open Editors says what happens: the area used last becomes that editor and its header offers
   Back (Blender's Back to Previous), the editor opens in a pop-up window, or the user is asked.
   Back also returns from following a link inside an editor (a linked group's Open). On a canvas a
   new window opens instead, and one already showing it is panned to (./canvas/windows.svelte.ts).
   On a phone it goes to its own tab, or the tab shown, with Back (docs/editors/window/phone.md). On
   a wall display there's no window: only the wall's own area widgets are found, and none is ever
   taken (docs/editors/dashboard/wall-display.md), so every Show and Open in… stays on the wall. */

import { EDITORS } from './editors.ts';
import { interfacePrefs, type OpenEditors } from './interface.svelte.ts';
import {
	activeWorkspace, embedded, isHomeArea, isWidgetArea, largestArea, layout, outerArea, shownAreas, workspaceAreas, type AreaLeaf, type BackEntry, type EditorType,
	type Space
} from './layout.svelte.ts';
import { openInWindow, revealWindow, windowOf } from './canvas/windows.svelte.ts';
import { areasOnScreen, onPhone, phone, phoneArea, phoneShown, tabFor } from './phone/phone.svelte.ts';
import { onWall, wallAreas } from './wall/wall-mode.svelte.ts';

const MAX_BACK = 10;

// ── The pop-up window ────────────────────────────────────────────────────────

/** One editor over the window. It isn't an area of the layout; its state for each editor type
    lasts the session, as the file dialog's does. */
export const popup = $state<{ open: boolean; area: AreaLeaf }>({
	open: false,
	area: { kind: 'area', id: 'popup', type: 'info', spaces: {} }
});

export function openPopup(type: EditorType): AreaLeaf {
	popup.area.type = type;
	popup.open = true;
	return popup.area;
}

export function closePopup(): void {
	popup.open = false;
	if (layout.hovered === popup.area.id) layout.hovered = null;
}

/** Put the pop-up's editor into the workspace, in the area it would have swapped. */
export function popupToArea(): void {
	const type = popup.area.type;
	const ws = activeWorkspace();
	if (ws?.canvas) {
		openInWindow(ws, type, { [type]: $state.snapshot(popup.area.spaces[type] ?? {}) as Space });
		return closePopup();
	}
	const leaf = swapTarget();
	if (!leaf) return;
	pushBack(leaf);
	leaf.spaces[type] = $state.snapshot(popup.area.spaces[type] ?? {}) as Space;
	leaf.type = type;
	closePopup();
}

// ── Asking ───────────────────────────────────────────────────────────────────

export const asking = $state<{ type: EditorType | null; resolve: ((how: Exclude<OpenEditors, 'ask'> | null) => void) | null }>({
	type: null,
	resolve: null
});

function ask(type: EditorType): Promise<Exclude<OpenEditors, 'ask'> | null> {
	asking.resolve?.(null);
	return new Promise((resolve) => {
		asking.type = type;
		asking.resolve = (how) => {
			asking.type = null;
			asking.resolve = null;
			resolve(how);
		};
	});
}

// ── Finding an area ──────────────────────────────────────────────────────────

/** The active workspace's areas of a type, those in its dashboards' widgets too, `first` (the
    one used last) first; the pop-up before them while it shows that type. */
export function areasOf(type: EditorType, first?: string | null): AreaLeaf[] {
	if (onWall()) return wallAreas().filter((a) => a.type === type);
	if (onPhone()) return phoneAreasOf(type);
	const ws = activeWorkspace();
	// A widget on a canvas shows only itself: Show opens another widget elsewhere.
	const found = ws ? shownAreas(ws).filter((a) => a.type === type && !isWidgetArea(a.id)) : [];
	found.sort((a, b) => Number(b.id === first) - Number(a.id === first));
	return popup.open && popup.area.type === type ? [popup.area, ...found] : found;
}

/** On a phone, the tab shown and the areas in its dashboard's widgets: all it shows. */
function phoneAreasOf(type: EditorType): AreaLeaf[] {
	const found = areasOnScreen().filter((a) => a.type === type);
	return popup.open && popup.area.type === type ? [popup.area, ...found] : found;
}

/** The area a swap takes: the one under the pointer (where the button was pressed), else the
    largest. None on Home, whose area can't be swapped (docs/editors/dashboard/home.md), or from
    inside a widget, whose area can't either. */
export function swapTarget(): AreaLeaf | undefined {
	if (onWall()) return undefined;
	if (onPhone()) return phoneShown();
	const ws = activeWorkspace();
	if (!ws || ws.home || (layout.hovered && embedded[layout.hovered])) return undefined;
	const leaf = workspaceAreas(ws).find((a) => a.id === layout.hovered) ?? largestArea(ws);
	return leaf && !isHomeArea(leaf.id) ? leaf : undefined;
}

/** An area showing `type`: the workspace's (the one used last first), else one made as
    Preferences says. Null when the user cancels. `free` passes over the workspace's areas it
    refuses (one pinned to another text). */
export async function editorArea(type: EditorType, first?: string | null, free?: (area: AreaLeaf) => boolean): Promise<AreaLeaf | null> {
	// File › Add's jump, read once: it belongs to the one open that asked for it.
	const jump = toWorkspace;
	toWorkspace = false;
	const here = areasOf(type, first);
	const found = here.find((a) => !free || free(a));
	// Only when the workspace in front has no area of the type at all: one it refuses (`free`)
	// is a reason to make another here, not to leave.
	if (!found) return (jump && !here.length ? inAnotherWorkspace(type, free) : null) ?? takeArea(type);
	reveal(found);
	return found;
}

/** On a canvas, pan to the window showing an area, when it's out of view. */
function reveal(leaf: AreaLeaf): void {
	const canvas = activeWorkspace()?.canvas;
	const win = canvas && windowOf(canvas, outerArea(leaf.id));
	if (win) revealWindow(canvas, win);
}

/** Every area of the type, or one made as Preferences says when there's none (selecting an
    agent in every Agents editor). */
export async function editorAreas(type: EditorType): Promise<AreaLeaf[]> {
	const jump = toWorkspace;
	toWorkspace = false;
	const found = areasOf(type);
	if (found.length) return found;
	const there = jump ? inAnotherWorkspace(type) : null;
	if (there) return [there];
	const made = await takeArea(type);
	return made ? [made] : [];
}

// ── Going to a workspace ─────────────────────────────────────────────────────

/** Set by `inItsWorkspace`, and read once, by the first editor looked for after it: that one
    is looked for in the other workspaces too, when the workspace in front has none of it. */
let toWorkspace = false;

/** Run `run` going to a workspace that shows the editor it opens, rather than taking an area of
    the one in front, when that one has none of it (File › Add, docs/editors/window/commands.md#top-bar-menus).
    Only the first editor `run` looks for is looked for so, and nothing after `run` is. */
export async function inItsWorkspace<T>(run: () => Promise<T>): Promise<T> {
	toWorkspace = true;
	try {
		return await run();
	} finally {
		toWorkspace = false;
	}
}

/** The area of `type` in another workspace, that workspace now shown; none on a phone or a
    wall, or when no other workspace shows one. Home is passed over: its area is its own. */
function inAnotherWorkspace(type: EditorType, free?: (area: AreaLeaf) => boolean): AreaLeaf | null {
	if (onPhone() || onWall()) return null;
	const fits = (a: AreaLeaf) => a.type === type && !isWidgetArea(a.id) && (!free || free(a));
	const ws = layout.workspaces.find((w) => w.id !== layout.active && !w.home && shownAreas(w).some(fits));
	if (!ws) return null;
	layout.active = ws.id;
	const found = areasOf(type).find((a) => !free || free(a)) ?? null;
	if (found) reveal(found);
	return found;
}

/** An area made for `type` as Preferences says, even when the workspace has one (they're all
    taken: pinned to another chat), or as `how` says (a task double-clicked in a list it's
    browsing opens in the pop-up). On a canvas, Preferences' choice is a new window. */
export async function takeArea(type: EditorType, chosen?: OpenEditors): Promise<AreaLeaf | null> {
	// A wall has no window to open it in.
	if (onWall()) return null;
	const ws = activeWorkspace();
	if (onPhone()) return phoneTake(type);
	if (ws?.canvas && !chosen) return openInWindow(ws, type);
	let how = chosen ?? interfacePrefs.open_editors;
	// Nothing to swap (Home): the pop-up, without asking.
	if (!swapTarget()) how = 'popup';
	if (how === 'ask') {
		const answer = await ask(type);
		if (!answer) return null;
		how = answer;
	}
	const leaf = how === 'swap' ? swapTarget() : undefined;
	return leaf ? swapInto(leaf, type) : openPopup(type);
}

/** On a phone: the tab of the editor's own, shown (a chat opened from a toast goes to the Chat
    tab), and it in that tab, with Back to what the tab showed unless it showed one already;
    an editor without a tab of its own in the tab shown, with Back. */
function phoneTake(type: EditorType): AreaLeaf {
	const tab = tabFor(type);
	if (!tab) return swapInto(phoneShown(), type);
	phone.tab = tab;
	const leaf = phoneArea(tab);
	return leaf.type === type ? leaf : swapInto(leaf, type);
}

/** The area becomes the editor, with Back to what it showed. */
function swapInto(leaf: AreaLeaf, type: EditorType): AreaLeaf {
	pushBack(leaf);
	leaf.type = type;
	return leaf;
}

// ── Back ─────────────────────────────────────────────────────────────────────

/** Remember what an area shows, before it's taken over or follows a link. `label` names it
    for Back ("Chats", "Summarize a File"). */
export function pushBack(leaf: AreaLeaf, label?: string): void {
	if (leaf.id === popup.area.id) return;
	const entry: BackEntry = {
		type: leaf.type,
		space: ($state.snapshot(leaf.spaces[leaf.type]) as Space | undefined) ?? null,
		label: label ?? EDITORS[leaf.type].label
	};
	leaf.back = [...(leaf.back ?? []), entry].slice(-MAX_BACK);
}

/** Back to what the area showed before. The editor's state is put back in place, so an editor
    showing it follows. */
export function goBack(leaf: AreaLeaf): void {
	const entry = leaf.back?.at(-1);
	if (!entry) return;
	leaf.back = leaf.back!.slice(0, -1);
	if (!leaf.back.length) delete leaf.back;
	const current = leaf.spaces[entry.type];
	if (entry.space && current) {
		for (const k of Object.keys(current)) if (!(k in entry.space)) delete current[k];
		Object.assign(current, entry.space);
	} else if (entry.space) leaf.spaces[entry.type] = entry.space;
	leaf.type = entry.type;
}

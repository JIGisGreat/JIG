/* The canvas's keys (docs/editors/node-editor/keymap.md), as Blender's. They go to the area under
   the pointer; inside a linked group or a locked workflow only the ones that change nothing work. */

import { findArea, layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { overlayOpen } from '#lib/utils/overlay_open.ts';
import { setView, viewFor } from '#lib/app/interface.svelte.ts';
import { registry } from '../registry.svelte.ts';
import { exitGroup, makeGroup, toggleGroup, ungroup } from '../grouping.ts';
import type { Actions } from './actions.ts';
import type { Canvas } from './placing.ts';

/** Keys that change nothing, so they also work inside a linked group. */
const VIEW_KEYS = new Set(['tab', 'n', 't', 'a', 'i', 'home', 'c']);

/** Save, run and cancel also reach the node editor used last while the pointer is over another
    kind of area, except a Text Editor, which saves its own text. */
function ownsGlobalKeys(c: Canvas): boolean {
	if (layout.hovered === c.area.id) return true;
	const over = findArea(layout.hovered)?.type;
	return over !== 'node' && over !== 'text' && layout.lastNode === c.area.id;
}

/** Ctrl+Enter and Esc work even while typing in a field, as in Blender. `menu`: the canvas has
    a menu of its own open, or a polygon being annotated, which Esc ends instead. */
export function globalKeys(c: Canvas, e: KeyboardEvent, menu: boolean): void {
	const { wf, editor } = c;
	if (registry.status !== 'ready' || !ownsGlobalKeys(c)) return;
	const key = e.key.toLowerCase();
	if (key === 'enter' && (e.ctrlKey || e.metaKey)) {
		e.preventDefault();
		e.stopPropagation();
		wf.run.start({ cache: editor.cacheMode(e.shiftKey), count: editor.runCount() });
	} else if (key === 'escape' && wf.run.running && !menu && !overlayOpen()) {
		wf.run.cancel();
	}
}

export function canvasKeys(c: Canvas, acts: Actions, e: KeyboardEvent): void {
	const { editor, space, area } = c;
	if (layout.hovered !== area.id || typing(e) || registry.status !== 'ready') return;
	const key = e.key.toLowerCase();
	const ctrl = e.ctrlKey || e.metaKey;
	const plain = !ctrl && !e.altKey && !e.shiftKey;
	if (editor.readonly && (!VIEW_KEYS.has(key) || (key === 'a' && e.shiftKey))) return;
	if (editor.readonly && key === 'c' && !(ctrl && !e.shiftKey && !e.altKey)) return;
	if (key === 'tab' && !e.shiftKey && !e.altKey) {
		if (ctrl) exitGroup(editor);
		else toggleGroup(editor);
	} else if (key === 'g' && ctrl && e.altKey) {
		ungroup(editor);
	} else if (key === 'g' && ctrl && !e.shiftKey) {
		makeGroup(editor);
	} else if (key === 'g' && plain) {
		acts.startGrab();
	} else if (key === 'n' && plain) {
		space.sidebar = !space.sidebar;
		// Opened with a node selected, it shows that node (QA-65).
		if (space.sidebar && editor.nodes.some((n) => n.selected)) space.tab = 'node';
	} else if (key === 't' && plain) {
		space.toolbar = !space.toolbar;
	} else if (key === 'a' && e.shiftKey && !ctrl && !e.altKey) {
		acts.openAddMenu(c.pointer());
	} else if (key === 'a' && plain) {
		editor.select('all');
	} else if (key === 'a' && e.altKey && !ctrl && !e.shiftKey) {
		editor.select('none');
	} else if (key === 'i' && ctrl && !e.altKey && !e.shiftKey) {
		editor.select('invert');
	} else if (key === 'home' && plain) {
		acts.frameAll();
	} else if (key === 'h' && ctrl && !e.shiftKey && !e.altKey) {
		editor.toggleUI('hide_unused');
	} else if (key === 'h' && plain) {
		editor.toggleUI('collapsed');
	} else if (key === 'h' && e.shiftKey && !ctrl && !e.altKey) {
		editor.togglePreview();
	} else if (key === 'm' && plain) {
		editor.toggleMute();
	} else if (key === 'j' && ctrl && !e.altKey && !e.shiftKey) {
		editor.joinInFrame();
	} else if (key === 'p' && e.altKey && !ctrl && !e.shiftKey) {
		editor.removeFromFrames();
	} else if (key === 'c' && ctrl && !e.shiftKey && !e.altKey) {
		// Selected text, in an output or a preview, is the browser's to copy (75a3); text left
		// selected in another area isn't what Ctrl+C over the canvas means.
		const sel = window.getSelection();
		if (sel && !sel.isCollapsed && c.root()?.contains(sel.anchorNode)) return;
		acts.copy();
	} else if (key === 'v' && ctrl && !e.shiftKey && !e.altKey) {
		acts.paste(c.pointer());
	} else if (key === 'd' && e.shiftKey && !ctrl && !e.altKey) {
		acts.duplicate();
	} else if (key === 'x' && ctrl && !e.shiftKey && !e.altKey) {
		editor.dissolveSelected();
	} else if (key === 'f2' && !ctrl && !e.shiftKey && !e.altKey) {
		acts.rename();
	} else if (key === 's' && e.shiftKey && !ctrl && !e.altKey) {
		acts.openSwapMenu();
	} else if (key === 'tab' && e.shiftKey && !ctrl && !e.altKey) {
		setView(area, 'snap', !viewFor(area).snap);
	} else {
		return;
	}
	e.preventDefault();
}

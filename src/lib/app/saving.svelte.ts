/* Saving (docs/editors/window/saving-and-undo.md#saving). Documents the user authors (workflows,
   texts, prompts, skills, widgets) are saved by hand, or by autosave when it's on; records (agents,
   tasks, automations, chats, dashboards, the database, files) are saved as they change.

   - Ctrl+S is the window's, so the browser never gets it: it saves what the area under the
     pointer shows (its editor gives `onSave`), says a record editor saves by itself, or else
     saves the node editor used last, as Blender's saves the file from anywhere.
   - A record editor's header says when its changes are being saved and when they're saved,
     from its stores' writes (`engineCall` with a `record` kind).
   - Autosave saves every document with unsaved changes on a timer (Preferences › Save & Load). */

import { anyDirty, workflows } from '#lib/graph/workflow.svelte.ts';
import { anyUnsavedText, texts } from '#lib/editors/text/texts.svelte.ts';
import { unsavedDrafts } from './drafts.svelte.ts';
import { report, writes } from './engine.svelte.ts';
import { EDITORS } from './editors.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { interfacePrefs } from './interface.svelte.ts';
import { findArea, layout } from './layout.svelte.ts';

// ── Ctrl+S ───────────────────────────────────────────────────────────────────

const savers = new Map<string, () => unknown>();

/** What Ctrl+S saves while the pointer is over this area. Call it in an `$effect`; it returns
    the cleanup. */
export function onSave(area: string, save: () => unknown): () => void {
	savers.set(area, save);
	return () => {
		if (savers.get(area) === save) savers.delete(area);
	};
}

/** Ctrl+S, wherever it was pressed. */
export function saveHere(): void {
	const area = findArea(layout.hovered);
	const own = area && savers.get(area.id);
	if (own) return void own();
	const auto = area && EDITORS[area.type]?.autosaved;
	if (auto) return report('info', auto(), {}, 2500);
	const last = layout.lastNode ? savers.get(layout.lastNode) : undefined;
	if (last) return void last();
	report('info', rpt('Nothing here to save.'), {}, 2000);

}

// ── Records' writes ──────────────────────────────────────────────────────────

export type WriteState = 'saving' | 'saved' | 'failed';

/** How a record editor's writes stand (its stores' `engineCall`s with a `record` kind): being
    saved, saved, or the last one failed. */
export function writeState(kinds: readonly string[]): WriteState {
	const ws = kinds.map((k) => writes[k]).filter((w) => !!w);
	if (ws.some((w) => w.pending)) return 'saving';
	return ws.some((w) => w.failed) ? 'failed' : 'saved';
}

/** Whether anything open has unsaved changes, for the browser to ask before the page is left,
    under sign-in too (`AccountGate.svelte`). */
export const unsavedWork = (): boolean => anyDirty() || anyUnsavedText() || unsavedDrafts().length > 0;

// ── Autosave ─────────────────────────────────────────────────────────────────

/** Documents with unsaved changes that save without asking: not a locked workflow, and not a
    new text, which needs a place first. */
function unsaved(): { name: string; save: () => Promise<boolean> }[] {
	return [
		...workflows.open.filter((w) => w.dirty && !w.doc.locked && !w.busy).map((w) => ({ name: w.name, save: () => w.save(true) })),
		...texts.open.filter((t) => t.dirty && t.path).map((t) => ({ name: t.name, save: () => t.save() })),
		...unsavedDrafts().filter((d) => !d.saving).map((d) => ({ name: d.name, save: () => d.save(true) }))
	];
}

/** Save every document with unsaved changes, as autosave does. */
export async function autosave(): Promise<void> {
	const all = unsaved();
	if (!all.length) return;
	const done = await Promise.all(all.map((d) => d.save().catch(() => false)));
	const n = done.filter(Boolean).length;
	if (n) report('info', n === 1 ? rpt('Auto saved “{name}”.', { name: all[done.indexOf(true)].name }) : rpt(['Auto saved {n} document.', 'Auto saved {n} documents.'], { n }), {}, 1500);

}

/** Run autosave on its timer while it's on (Preferences › Save & Load). Call in an `$effect`. */
export function autosaveTimer(): (() => void) | undefined {
	if (!interfacePrefs.autosave) return;
	const t = setInterval(() => void autosave(), interfacePrefs.autosave_minutes * 60_000);
	return () => clearInterval(t);
}

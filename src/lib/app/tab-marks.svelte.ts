/* What the top bar's workspace tabs mark (docs/editors/window/status-bar.md#system-notifications):
   the unsaved changes their editors show, the agents' questions waiting there, and the runs that
   finished or failed there since each was last open, with each tab's tooltip saying so. Made once
   by the top bar, which lasts as long as the window. */

import { findOpen } from '#lib/graph/workflow.svelte.ts';
import type { NodeSpace } from '#lib/graph/NodeEditor.svelte';
import { findText, type TextSpace } from '#lib/editors/text/texts.svelte.ts';
import { approvalsIn } from '#lib/editors/chat/chats.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { unsavedDrafts } from './drafts.svelte.ts';
import { EDITORS } from './editors.ts';
import { activeWorkspace, layout, shownAreas, type Workspace } from './layout.svelte.ts';
import { outcomes } from './outcomes.svelte.ts';

/** What the workspace's editors show that has unsaved changes (workflows, texts, and the
    prompts, skills or widgets an editor edits), by key, with names. */
function unsavedIn(ws: Workspace | undefined): Map<string, string> {
	const out = new Map<string, string>();
	for (const a of ws ? shownAreas(ws) : []) {
		if (a.type === 'node') {
			const wf = findOpen((a.spaces.node as NodeSpace | undefined)?.workflow);
			if (wf?.dirty) out.set(`w:${wf.id}`, wf.name);
		} else if (a.type === 'text') {
			const text = findText((a.spaces.text as TextSpace | undefined)?.text);
			if (text?.dirty) out.set(`t:${text.key}`, text.name);
		} else if (EDITORS[a.type]?.drafts) {
			const prefix = EDITORS[a.type].drafts!;
			for (const d of unsavedDrafts()) if (d.key.startsWith(prefix)) out.set(`d:${d.key}`, d.name);
		}
	}
	return out;
}

export class TabMarks {
	/** What each tab marks as unsaved: everything in the active workspace, and in the others only
	    what the active one doesn't show already, so a mark elsewhere means something else. */
	marks = $derived.by(() => {
		const active = unsavedIn(activeWorkspace());
		const out: Record<string, string[]> = {};
		for (const ws of layout.workspaces) {
			const mine = ws.id === layout.active ? active : unsavedIn(ws);
			out[ws.id] = [...mine].filter(([k]) => ws.id === layout.active || !active.has(k)).map(([, name]) => name);
		}
		return out;
	});

	/** Questions each other tab shows the place of (the one in front shows them already). */
	asking = $derived(Object.fromEntries(layout.workspaces.map((ws) => [ws.id, ws.id === layout.active ? 0 : approvalsIn(ws).length])));

	/** What finished and what failed in each other workspace since it was last open, by name. */
	ended = $derived.by(() => {
		const out: Record<string, { done: string[]; failed: string[] }> = {};
		for (const o of outcomes.list) {
			const e = out[o.workspace] ?? { done: [], failed: [] };
			out[o.workspace] = e;
			const names = o.ok ? e.done : e.failed;
			if (!names.includes(o.name)) names.push(o.name);
		}
		return out;
	});

	quoted = (names: string[]): string => listOf(names.map((name) => t('“{name}”', { name })));

	/** The tab's tooltip: a sentence for each thing it marks, then what it does. */
	title(ws: Workspace): string {
		const names = this.marks[ws.id] ?? [];
		const e = this.ended[ws.id];
		const said = [
			this.asking[ws.id] ? tip(['An agent is waiting for your answer here.', '{n} questions are waiting for your answer here.'], { n: this.asking[ws.id] }) : '',
			e?.failed.length ? tip('Failed: {names}.', { names: this.quoted(e.failed) }) : '',
			e?.done.length ? tip('Finished: {names}.', { names: this.quoted(e.done) }) : '',
			names.length ? tip('Unsaved changes: {names}.', { names: listOf(names) }) : '',
			ws.home ? tip('Home: your dashboard, always first. Right-click for more') : tip('Double-click to rename, drag to reorder, right-click for more')
		];
		return said.filter(Boolean).join(' ');
	}
}

/* Show a saved workflow in a node editor of this workspace: the one used last, else the first,
   else one opened as Preferences › Interface says
   (docs/editors/window/editor-types.md#opening-editors). For everything that refers to workflows
   (the File menu, the Resource Manager, an automation's or a task's Open, a task's links, an
   agent's behaviour). Also closing one wherever it's shown, and deleting one
   (docs/editors/resource-manager.md#deleting). */

import { report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { layout, shownAreas } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { nodeSpace, type NodeSpace } from './NodeEditor.svelte';
import type { WorkflowDoc } from './types.ts';
import { api, closeWorkflow, findOpen, openWorkflow, refreshSaved, type Workflow } from './workflow.svelte.ts';

export async function showWorkflow(id: string): Promise<void> {
	// Opened first, so an area opened for it shows it at once rather than picking its own.
	const wf = await openWorkflow(id);
	if (!wf) return;
	const target = await editorArea('node', layout.lastNode);
	if (target) nodeSpace(target).workflow = wf.id;
}

/** Close a workflow in every area showing it, which then shows none. */
export function closeEverywhere(wf: Workflow): void {
	const id = wf.id;
	closeWorkflow(wf);
	for (const ws of layout.workspaces) {
		for (const a of shownAreas(ws)) {
			const sp = a.spaces.node as NodeSpace | undefined;
			if (sp?.workflow === id) sp.workflow = null;
		}
	}
}

const path = (id: string) => `/api/workflows/${encodeURIComponent(id)}`;

/** Delete a saved workflow and close it wherever it's open, unsaved changes and all: an undo
    step that saves it again. One never saved is only closed, as Close without saving does. */
export async function deleteWorkflow(id: string): Promise<boolean> {
	const open = findOpen(id);
	if (open && !open.persisted) {
		closeEverywhere(open);
		return true;
	}
	const into = history.into;
	let doc: WorkflowDoc;
	try {
		doc = await api<WorkflowDoc>(path(id));
		await api(path(id), { method: 'DELETE' });
	} catch (e) {
		report('error', rpt('Couldn\'t delete the workflow: {error}', { error: message(e) }));
		return false;
	}
	const closeIt = () => {
		const wf = findOpen(id);
		if (wf) closeEverywhere(wf);
	};
	closeIt();
	void refreshSaved();
	history.push({
		name: t('Delete Workflow'),
		deletes: true,
		undo: async () => {
			await api(path(id), { method: 'PUT', body: JSON.stringify(doc) });
			await refreshSaved();
		},
		redo: async () => {
			await api(path(id), { method: 'DELETE' });
			closeIt();
			await refreshSaved();
		}
	}, into);
	return true;
}

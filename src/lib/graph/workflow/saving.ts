/* Writing an open workflow to the engine (docs/editors/window/saving-and-undo.md#saving). The save
   sends the revision the workflow was read or last saved at, and the engine refuses it if the
   saved workflow has changed since (another tab, an agent, a node): the user chooses between
   keeping the other's version and replacing it with theirs, and nothing is overwritten unseen
   (docs/architecture/operations/how-it-works.md#whole-document-writes). */

import { askEither } from '#lib/app/asking.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { ApiError, message } from '#lib/app/errors.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import type { WorkflowDoc } from '../types.ts';
import { changeKey } from './steps.ts';
import { api, getWorkflow, type Workflow } from './open-workflow.svelte.ts';

/** Save `wf`. `quiet` (autosave, or a save another action needs first) says nothing when it's
    saved, and never asks: a workflow changed elsewhere is left unsaved with a warning.
    `overwrite` saves without checking, the user having chosen to. */
export async function saveWorkflow(wf: Workflow, quiet: boolean, overwrite = false): Promise<boolean> {
	const doc = wf.toDocument();
	let found = '';
	wf.busy = true;
	try {
		// The engine writes nothing when it's saved already (docs/architecture/logging.md#saves).
		const expect = overwrite || !wf.persisted || wf.revision === null ? '' : `?expect=${encodeURIComponent(wf.revision)}`;
		const { saved, revision } = await api<{ saved: boolean; revision: string }>(`/api/workflows/${doc.id}${expect}`, { method: 'PUT', body: JSON.stringify(doc) });
		wf.revision = revision;
		warned.delete(wf);
		wf.baseline = changeKey(doc);
		wf.persisted = true;
		if (!quiet && saved) toast.success(rpt('Saved “{name}”', { name: doc.name }), 2000);
		else if (!quiet) toast.info(rpt('“{name}” is already saved', { name: doc.name }), 2000);
		// The engine announces the save; the library, the saved list and links follow it
		// (`followChange` in `../workflow.svelte.ts`).
		return true;
	} catch (e) {
		if (!(e instanceof ApiError && e.code === 'changed')) {
			report('error', rpt('Save failed: {error}', { error: message(e) }));
			return false;
		}
		found = String(e.info.revision ?? '');
	} finally {
		wf.busy = false;
	}
	return changedElsewhere(wf, doc, quiet, found);
}

/** The version found saved elsewhere that each workflow's Auto Save has warned of: said once,
    not at every try, until another is saved there or this one is. */
const warned = new WeakMap<Workflow, string>();

async function changedElsewhere(wf: Workflow, doc: WorkflowDoc, quiet: boolean, found: string): Promise<boolean> {
	const name = doc.name;
	if (quiet) {
		if (warned.get(wf) === found) return false;
		warned.set(wf, found);
		report('warning', rpt('“{name}” was changed elsewhere, so it wasn\'t saved. Save it to choose between that version and yours.', { name }));
		return false;
	}
	const choice = await askEither({
		title: rpt('“{name}” changed elsewhere', { name }),
		description: rpt('Another tab, an agent or a node saved “{name}” since you opened it. Overwrite replaces that version with yours; Reload shows that version and discards your unsaved changes.', { name }),
		label: rpt('Overwrite'),
		other: rpt('Reload')
	});
	if (choice === 'first') return saveWorkflow(wf, false, true);
	if (choice === 'other') {
		try {
			wf.load(await getWorkflow(wf.id));
		} catch (e) {
			report('error', rpt('Couldn\'t reload “{name}”: {error}', { name, error: message(e) }));
		}
	}
	return false;
}

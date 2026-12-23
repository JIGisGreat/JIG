/* Move to New Workflow (docs/graph/groups.md#move-to-new-workflow): the group the dialog
   (`MoveGroupDialog.svelte`, mounted once in the window) is asking about, and the move, which the
   engine makes on the saved workflow, so one with unsaved changes is saved first, as Lock does. */

import { report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { assetDefaults } from '#lib/editors/assets/library.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import type { AssetMeta, WorkflowDoc } from '../types.ts';
import { api, type Workflow } from './open-workflow.svelte.ts';

export const moving = $state<{ wf: Workflow | null; group: string; name: string; asset: AssetMeta }>({
	wf: null,
	group: '',
	name: '',
	asset: {}
});

/** Ask for the new workflow's name and metadata: the group's, with Preferences' defaults for
    what it hasn't. */
export async function askMoveGroup(wf: Workflow, group: string, name: string, asset: AssetMeta | null | undefined): Promise<void> {
	const meta = { ...(await assetDefaults()), ...$state.snapshot(asset ?? {}) };
	Object.assign(moving, { wf, group, name, asset: meta });
}

/** Move the group out, saving the workflow first if it has unsaved changes or was never saved.
    What the engine saved becomes an undo step here. */
export async function moveGroup(wf: Workflow, group: string, name: string, asset: AssetMeta): Promise<boolean> {
	if ((wf.dirty || !wf.persisted) && !(await wf.save(true))) return false;
	try {
		const moved = await api<{ workflow: string; key: string; source: WorkflowDoc; revision: string }>(
			`/api/workflows/${encodeURIComponent(wf.id)}/groups/${encodeURIComponent(group)}/move`,
			{ method: 'POST', body: JSON.stringify({ name, asset }) }
		);
		wf.takeSaved({ ...moved.source, revision: moved.revision }, t('Move to New Workflow'));
		toast.success(rpt('Moved to the new workflow “{name}”, and linked here', { name: moved.source.groups[moved.key]?.name ?? name }), 3000);
		return true;
	} catch (e) {
		report('error', rpt('Couldn\'t move “{name}” to a new workflow: {error}', { name, error: message(e) }));
		return false;
	}
}

/* The default content's states, and restoring one (docs/library/sharing/defaults.md):
   Preferences › Defaults, File › Revert to Default and the chat's first start. */

import { api, findOpen, getWorkflow } from '#lib/graph/workflow.svelte.ts';
import { report } from './engine.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';

export interface DefaultState {
	kind: 'workflow' | 'catalogue' | 'agent' | 'automation' | 'dashboard' | 'layout' | 'prompt' | 'skill' | 'task' | 'workspace';
	id: string;
	name: string;
	status: 'unchanged' | 'changed' | 'deleted' | 'new';
	locked?: boolean;
}

export async function listDefaults(): Promise<DefaultState[]> {
	return (await api<{ defaults: DefaultState[] }>('/api/defaults')).defaults;
}

/** Revert a default to the shipped copy, or bring it back. Open copies follow the change. */
export async function restoreDefault(id: string, name: string): Promise<boolean> {
	try {
		await api(`/api/defaults/${encodeURIComponent(id)}/restore`, { method: 'POST' });
		// The user asked for the shipped copy, so an open copy shows it, unsaved changes and all
		// replaced.
		const wf = findOpen(id);
		if (wf) wf.load(await getWorkflow(id));
		return true;
	} catch (e) {
		report('error', rpt('Couldn\'t restore “{name}”: {error}', { name, error: e instanceof Error ? e.message : String(e) }));
		return false;
	}
}

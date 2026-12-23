/* Preferences' scope (docs/library/projects.md#settings): All Projects edits Preferences' own,
   and a project its overrides, as VS Code's User and Workspace tabs. The project chosen is
   `scope` in `environment.svelte.ts`, which the variables follow, starting on the window's
   (`PreferencesEditor`); here are the default models with a project chosen. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { engineCallOrThrow, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import type { DefaultKind } from '#lib/graph/types.ts';
import { loadEnvironment, scope, scopeQuery } from './environment.svelte.ts';

interface Defaults {
	/** What a field left empty uses in the project, by kind: its own, or Preferences'. */
	defaults: Record<string, string>;
	/** The kinds the project sets itself, and to what. */
	own: Record<string, string>;
	/** The kinds its image model needs set beside it (`models.needs`). */
	needs?: DefaultKind[];
}

export const projectScope = $state<{ defaults: Defaults }>({ defaults: { defaults: {}, own: {} } });

async function loadDefaults(): Promise<void> {
	if (!scope.project) return;
	try {
		projectScope.defaults = await engineCallOrThrow<Defaults>('GET', `/api/models/defaults${scopeQuery()}`);
	} catch {
		projectScope.defaults = { defaults: {}, own: {} };
	}
}

/** Edit `project`'s settings, or with null Preferences' own. */
export async function choose(project: string | null): Promise<void> {
	if (scope.project === project) return;
	scope.project = project;
	await Promise.all([loadEnvironment(), loadDefaults()]);
}

/** Set the chosen project's default model of `kind`; empty uses Preferences' again. */
export async function setProjectDefault(kind: DefaultKind, model: string): Promise<void> {
	try {
		projectScope.defaults = await engineCallOrThrow<Defaults>('PUT', `/api/models/defaults/${kind}${scopeQuery()}`, { model });
	} catch (e) {
		report('error', rpt("Couldn't set the project's default model: {error}", { error: message(e) }));
	}
}

onDataChange((c) => {
	// The project being edited was deleted: back to All Projects, whose settings still exist.
	if (c.what === 'projects' && c.action === 'deleted' && scope.project && c.key === scope.project) {
		void choose(null);
		return;
	}
	if (!['projects', 'connections', '*'].includes(c.what) || (c.what === 'projects' && c.action === 'items')) return;
	void loadDefaults();
});

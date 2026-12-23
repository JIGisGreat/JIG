/* Environment variables, as the engine sees them
   (docs/architecture/deployment/settings.md#settings). Preferences edits them: JIG saves its
   changes in its settings and applies them to the engine right away. With a project chosen
   (`scope`), the project's overrides, which its runs read (docs/library/projects.md#settings). */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { engineCallOrThrow, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';

export interface Variable {
	name: string;
	/** Null when unset (a variable JIG removes). */
	value: string | null;
	/** `system`: as the OS set it. `added` / `changed` / `removed`: JIG's change. `project`: the
	    chosen project's own value (null when it unsets it). */
	source: 'system' | 'added' | 'changed' | 'removed' | 'project';
	/** The OS's value, if it sets one. */
	system: string | null;
	/** Only read when the engine starts: a change needs a restart. */
	startup: boolean;
	/** Set only in the system's environment (compose, the OS): Preferences can't change it. */
	system_only: boolean;
	/** A startup variable whose value isn't the one the engine started with. */
	restart: boolean;
	/** Sealed in the settings and hidden until shown: by its name, or marked
	    (docs/architecture/sign-in/secrets.md#secrets). */
	secret: boolean;
	/** Marked secret by the user, rather than by its name: the mark can be taken off. */
	marked: boolean;
	/** A saved secret still sealed until the password is given after a start: no value. */
	locked: boolean;
	/** With a project chosen: Preferences' value, which the project uses unless it sets one. */
	preferences?: string | null;
	/** With a project chosen: the engine's alone, the same in every project. */
	engine?: boolean;
}

/** The project Preferences edits, by key; null for All Projects, Preferences' own. */
export const scope = $state<{ project: string | null }>({ project: null });

/** The query a scoped request adds. */
export const scopeQuery = () => (scope.project ? `?project=${encodeURIComponent(scope.project)}` : '');

export const environment = $state<{
	variables: Variable[];
	/** There's an account whose key seals the secrets; without one they're kept plain. */
	sealing: boolean;
	/** The engine's rule for a name that looks secret (`SECRET_NAME`), case ignored. */
	secret_name: RegExp | null;
	loaded: boolean;
	error: string | null;
}>({
	variables: [],
	sealing: true,
	secret_name: null,
	loaded: false,
	error: null
});

/** A name that looks like it holds a secret, for one not saved yet, by the engine's rule; saved
    ones say `secret`, as the engine decides. */
export const isSecret = (name: string) => environment.secret_name?.test(name) ?? false;

/** A valid variable name: letters, digits and underscores, not starting with a digit. */
export const validName = (name: string) => /^[A-Za-z_][A-Za-z0-9_]*$/.test(name);

export async function loadEnvironment(): Promise<void> {
	try {
		const listed = await engineCallOrThrow<{ variables: Variable[]; sealing: boolean; secret_name: string }>('GET', `/api/environment${scopeQuery()}`);
		environment.variables = listed.variables;
		environment.sealing = listed.sealing;
		environment.secret_name = new RegExp(listed.secret_name, 'i');
		environment.error = null;
	} catch (e) {
		environment.error = message(e);
	} finally {
		environment.loaded = true;
	}
}

async function change(method: string, path: string, body?: unknown): Promise<boolean> {
	try {
		const updated = await engineCallOrThrow<Variable>(method, path, body);
		const rest = environment.variables.filter((v) => v.name !== updated.name);
		// A variable JIG added and then removed is gone, not "removed"; a project's is kept.
		const gone = updated.value === null && updated.system === null && updated.source !== 'project' && !updated.preferences;
		environment.variables = (gone ? rest : [...rest, updated]).sort((a, b) => a.name.localeCompare(b.name));
		return true;
	} catch (e) {
		report('error', rpt("Couldn't change the variable: {error}", { error: message(e) }));
		return false;
	}
}

const url = (name: string, path = '') => `/api/environment/${encodeURIComponent(name)}${path}${scopeQuery()}`;

/** `secret` marks it secret, or not, when its name doesn't say so; left out, it stays as it is. */
export const setVariable = (name: string, value: string, secret?: boolean) => change('PUT', url(name), { value, secret });
export const removeVariable = (name: string) => change('DELETE', url(name));
/** Back to the system's value; with a project chosen, to Preferences'. */
export const resetVariable = (name: string) => change('POST', url(name, '/reset'));

// Variables changed by a workflow or another tab: read them again if they've been shown.
onDataChange((c) => {
	// The project being edited was deleted: Preferences' own settings are shown instead
	// (`project-scope.svelte.ts`), not this project's, which are gone.
	if (c.what === 'projects' && c.action === 'deleted' && scope.project && c.key === scope.project) return;
	if ((c.what === 'environment' || (c.what === 'projects' && c.action !== 'items') || c.what === '*') && environment.loaded) void loadEnvironment();
});

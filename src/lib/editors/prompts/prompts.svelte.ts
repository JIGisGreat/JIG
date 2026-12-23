/* One prompt as the Prompts editor shows it (docs/editors/prompts.md): the library's summary
   (`library.prompts`) plus its template, the workflows and agents that use it and its size, from
   `GET /api/prompts/<id>`. It's edited as a draft, saved by hand
   (docs/editors/window/saving-and-undo.md#saving). The template helpers are
   `utils/format_string.ts`. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { draftFor, type Draft, type DraftKind } from '#lib/app/drafts.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { usedNames } from '#lib/utils/format_string.ts';
import {
	createPrompt, declared, library, promptId, writePrompt, type PromptAsset, type PromptVariable
} from '#lib/editors/assets/library.svelte.ts';

export interface PromptDetail extends PromptAsset {
	template: string;
	/** The saved workflows that link it (by id) and the agents whose system prompt it is (by
	    key). */
	used_by: { kind: 'workflow' | 'agent'; id: string; name: string }[];
	/** Its template, roughly in tokens, before its variables are filled in. */
	tokens: number;
}

export async function getPrompt(key: string): Promise<PromptDetail | null> {
	try {
		const res = await fetch(`/api/prompts/${encodeURIComponent(promptId(key))}`);
		if (!res.ok) return null;
		return (await res.json()) as PromptDetail;
	} catch {
		return null;
	}
}

/** The saved prompt filled in with `values` (by variable name), the rest from their defaults:
    the text, or why it can't be filled. */
export async function fillPrompt(key: string, values: Record<string, unknown>): Promise<{ text: string } | { error: string }> {
	try {
		return await api<{ text: string }>(`/api/prompts/${encodeURIComponent(promptId(key))}/fill`, {
			method: 'POST',
			body: JSON.stringify({ values })
		});
	} catch (e) {
		return { error: e instanceof Error ? e.message : String(e) };
	}
}

// ── Its draft ────────────────────────────────────────────────────────────────

/** What the Prompts editor edits: its front matter and template. */
export interface PromptFields {
	name: string;
	description: string;
	template: string;
	variables: ReturnType<typeof declared>;
	catalogue: string | null;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
}

export const promptFields = (p: PromptAsset, template: string): PromptFields => ({
	name: p.name,
	description: p.description ?? '',
	template,
	variables: declared(p),
	catalogue: p.catalogue ?? null,
	tags: [...(p.tags ?? [])],
	author: p.author ?? '',
	licence: p.licence ?? '',
	copyright: p.copyright ?? ''
});

const PROMPT: DraftKind<PromptFields> = {
	get label() {
		return t('Prompt');
	},
	async write(key, changes, doc) {
		const done = await writePrompt(key, changes);
		return done ? promptFields(done, doc.template) : null;
	}
};

/** The prompt's draft, made from what was read the first time. */
export const promptDraft = (d: PromptDetail): Draft<PromptFields> => draftFor(d.key, PROMPT, () => promptFields(d, d.template));

/** Its variables as the draft has them: the declared ones, then any other the template uses,
    as text with no default, as the engine reads them (`prompts/`). */
export function draftVariables(doc: PromptFields): PromptVariable[] {
	const names = new Set(doc.variables.flatMap((v) => [v.name, v.id]));
	const found = [...usedNames(doc.template)].filter((n) => !names.has(n));
	return [
		...doc.variables.map((v) => ({ ...v, found: false }) as PromptVariable),
		...found.map((n) => ({ id: n, name: n, type: 'string', default: null, description: '', found: true }) as PromptVariable)
	];
}

/** A copy of a prompt as it's edited: its front matter and template. */
export async function duplicatePrompt(doc: PromptFields): Promise<PromptAsset | null> {
	const made = await createPrompt(doc.name, doc.template, doc.description, t('Duplicate Prompt'), doc.variables);
	if (!made) return null;
	const rest: Partial<PromptAsset> = {};
	if (doc.catalogue) rest.catalogue = doc.catalogue;
	if (doc.tags.length) rest.tags = doc.tags;
	// Always, so the copy has its own, not Preferences' defaults a new one gets.
	rest.author = doc.author;
	rest.licence = doc.licence;
	rest.copyright = doc.copyright;
	if (!Object.keys(rest).length) return made;
	try {
		const done = await api<PromptAsset>(`/api/prompts/${encodeURIComponent(promptId(made.key))}`, { method: 'PATCH', body: JSON.stringify(rest) });
		library.prompts = library.prompts.map((x) => (x.key === done.key ? done : x));
		return done;
	} catch (e) {
		report('error', `${e instanceof Error ? e.message : e}`);
	}
	return made;
}


/* Skills and prompts in the library (./library.svelte.ts): creating, changing and deleting them.
   A change is an undo step, or goes to the draft while it has unsaved changes; saving a draft
   writes it and isn't one. */

import { report } from '#lib/app/engine.svelte.ts';
import { dropDraft, findDraft } from '#lib/app/drafts.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { library, type PromptAsset, type SkillAsset } from './library.svelte.ts';

// ── Skills (docs/ai/skills/README.md) ─────────────────────────────────────────

/** A skill or prompt request; failures are reported and give null. */
async function skillCall<T>(method: string, path: string, body?: unknown): Promise<T | null> {
	try {
		return await api<T>(path, { method, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
	} catch (e) {
		report('error', `${e instanceof Error ? e.message : e}`);
		return null;
	}
}

const skillId = (key: string) => key.replace(/^skill:/, '');

/** A new skill, with its SKILL.md; undoing deletes it. */
export async function createSkill(
	name = newName('New Skill'),
	description = newName('When to use it: an agent reads this to decide'),
	instructions = newName('What to do, step by step.'),
	step = t('New Skill')
): Promise<SkillAsset | null> {
	const made = await skillCall<SkillAsset>('POST', '/api/skills', { name, description, instructions });
	if (!made) return null;
	library.skills = [...library.skills, made];
	history.push({
		name: step,
		undo: async () => void (await skillCall('DELETE', `/api/skills/${skillId(made.key)}`)),
		redo: async () => void (await skillCall('POST', '/api/skills', { name, description, instructions }))
	});
	return made;
}

/** Change a skill's front matter (name, description, catalogue, tags, tools…) or, with
    `instructions`, the rest of its SKILL.md; `before` gives what undo puts back for fields the
    summary doesn't hold (its instructions). Undoing puts it back. */
export async function updateSkill(
	s: SkillAsset,
	changes: Partial<Pick<SkillAsset, 'name' | 'description' | 'catalogue' | 'tags' | 'author' | 'licence' | 'copyright' | 'tools'>> & { instructions?: string },
	step = t('Change Skill'),
	was: Record<string, unknown> = {}
): Promise<SkillAsset | null> {
	// Being edited with unsaved changes, it changes with them
	// (docs/editors/window/saving-and-undo.md#saving).
	const draft = findDraft(s.key);
	if (draft?.dirty) {
		draft.change(changes, step);
		return s;
	}
	const into = history.into;
	const before = Object.fromEntries(Object.keys(changes).map((k) => [k, k in was ? was[k] : ((s as unknown as Record<string, unknown>)[k] ?? null)]));
	const done = await skillCall<SkillAsset>('PATCH', `/api/skills/${skillId(s.key)}`, changes);
	if (!done) return null;
	library.skills = library.skills.map((x) => (x.key === done.key ? done : x));
	history.push({
		name: step,
		undo: async () => void (await skillCall('PATCH', `/api/skills/${skillId(s.key)}`, before)),
		redo: async () => void (await skillCall('PATCH', `/api/skills/${skillId(s.key)}`, changes))
	}, into);
	return done;
}

/** Write a skill's changes as saved from its draft: saving isn't an undo step. */
export async function writeSkill(key: string, changes: Record<string, unknown>): Promise<SkillAsset | null> {
	const done = await skillCall<SkillAsset>('PATCH', `/api/skills/${skillId(key)}`, changes);
	if (done) library.skills = library.skills.map((x) => (x.key === done.key ? done : x));
	return done;
}

/** Delete a skill and its folder. Not an undo step: the editor asks first. */
export async function deleteSkill(s: SkillAsset): Promise<void> {
	if (!(await skillCall('DELETE', `/api/skills/${skillId(s.key)}`))) return;
	library.skills = library.skills.filter((x) => x.key !== s.key);
	dropDraft(s.key);
}

// ── Prompts (docs/ai/prompts.md) ───────────────────────────────────────

export const promptId = (key: string) => key.replace(/^prompt:/, '');

/** The prompt's variables as its front matter declares them (the ones only found in the
    template are left out): what a change to its variables starts from. */
export const declared = (p: PromptAsset) =>
	p.variables.filter((v) => !v.found).map(({ id, name, type, default: d, description }) => ({ id, name, type, default: d, description }));

export type PromptChanges = Partial<Pick<PromptAsset, 'name' | 'description' | 'catalogue' | 'tags' | 'author' | 'licence' | 'copyright'>> & {
	template?: string;
	variables?: ReturnType<typeof declared>;
};

/** A new prompt file; undoing deletes it. */
export async function createPrompt(
	name = newName('New Prompt'),
	template = '',
	description = '',
	step = t('New Prompt'),
	variables: ReturnType<typeof declared> = []
): Promise<PromptAsset | null> {
	const body = { name, template, description, variables };
	const made = await skillCall<PromptAsset>('POST', '/api/prompts', body);
	if (!made) return null;
	library.prompts = [...library.prompts, made];
	history.push({
		name: step,
		undo: async () => void (await skillCall('DELETE', `/api/prompts/${promptId(made.key)}`)),
		redo: async () => void (await skillCall('POST', '/api/prompts', body))
	});
	return made;
}

/** Change a prompt's front matter (name, description, variables, catalogue, tags…) or, with
    `template`, the rest of its file; `was` gives what undo puts back for fields the summary
    doesn't hold as they're sent (its template). Undoing puts it back. */
export async function updatePrompt(p: PromptAsset, changes: PromptChanges, step = t('Change Prompt'), was: Record<string, unknown> = {}): Promise<PromptAsset | null> {
	const draft = findDraft(p.key);
	if (draft?.dirty) {
		draft.change(changes, step);
		return p;
	}
	const current: Record<string, unknown> = { ...p, variables: declared(p) };
	const into = history.into;
	const before = Object.fromEntries(Object.keys(changes).map((k) => [k, k in was ? was[k] : (current[k] ?? null)]));
	const done = await skillCall<PromptAsset>('PATCH', `/api/prompts/${promptId(p.key)}`, changes);
	if (!done) return null;
	library.prompts = library.prompts.map((x) => (x.key === done.key ? done : x));
	history.push({
		name: step,
		undo: async () => void (await skillCall('PATCH', `/api/prompts/${promptId(p.key)}`, before)),
		redo: async () => void (await skillCall('PATCH', `/api/prompts/${promptId(p.key)}`, changes))
	}, into);
	return done;
}

/** Delete a prompt's file. Not an undo step: the editor asks first. Workflows that link it keep
    its sockets. */
export async function deletePrompt(p: PromptAsset): Promise<void> {
	if (!(await skillCall('DELETE', `/api/prompts/${promptId(p.key)}`))) return;
	library.prompts = library.prompts.filter((x) => x.key !== p.key);
	dropDraft(p.key);
}

/** Write a prompt's changes as saved from its draft: saving isn't an undo step. */
export async function writePrompt(key: string, changes: PromptChanges): Promise<PromptAsset | null> {
	const done = await skillCall<PromptAsset>('PATCH', `/api/prompts/${promptId(key)}`, changes);
	if (done) library.prompts = library.prompts.map((x) => (x.key === done.key ? done : x));
	return done;
}

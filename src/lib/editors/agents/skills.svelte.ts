/* One skill as the Skills editor shows it (docs/editors/skills.md): the library's summary
   (`library.skills`) plus its instructions, its other files, the agents that use it and its size,
   from `GET /api/skills/<id>`. It's edited as a draft, saved by hand
   (docs/editors/window/saving-and-undo.md#saving). */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { draftFor, type Draft, type DraftKind } from '#lib/app/drafts.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { createSkill, library, writeSkill, type SkillAsset } from '#lib/editors/assets/library.svelte.ts';
import type { ToolEntry } from '#lib/editors/chat/agents.svelte.ts';

export interface SkillDetail extends SkillAsset {
	instructions: string;
	/** Its folder, holding SKILL.md and its other files. */
	folder: string;
	/** Its other files, as paths in its folder. */
	files: string[];
	used_by: { key: string; name: string }[];
	/** Its instructions, roughly in tokens: what loading it adds to a conversation. */
	tokens: number;
}

export const skillId = (key: string) => key.replace(/^skill:/, '');

export async function getSkill(key: string): Promise<SkillDetail | null> {
	try {
		const res = await fetch(`/api/skills/${encodeURIComponent(skillId(key))}`);
		if (!res.ok) return null;
		return (await res.json()) as SkillDetail;
	} catch {
		return null;
	}
}

/** What the Skills editor edits: its front matter and instructions. */
export interface SkillFields {
	name: string;
	description: string;
	instructions: string;
	tools: ToolEntry[];
	catalogue: string | null;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
}

export const skillFields = (s: SkillAsset, instructions: string): SkillFields => ({
	name: s.name,
	description: s.description ?? '',
	instructions,
	tools: $state.snapshot(s.tools ?? []) as ToolEntry[],
	catalogue: s.catalogue ?? null,
	tags: [...(s.tags ?? [])],
	author: s.author ?? '',
	licence: s.licence ?? '',
	copyright: s.copyright ?? ''
});

const SKILL: DraftKind<SkillFields> = {
	get label() {
		return t('Skill');
	},
	async write(key, changes, doc) {
		const done = await writeSkill(key, changes);
		return done ? skillFields(done, doc.instructions) : null;
	}
};

/** The skill's draft, made from what was read the first time. */
export const skillDraft = (d: SkillDetail): Draft<SkillFields> => draftFor(d.key, SKILL, () => skillFields(d, d.instructions));

/** A copy of a skill as it's edited: its front matter and instructions. Its other files stay with
    the original. */
export async function duplicateSkill(s: SkillFields): Promise<SkillAsset | null> {
	const made = await createSkill(s.name, s.description, s.instructions, t('Duplicate Skill'));
	if (!made) return null;
	const rest: Partial<SkillAsset> = {};
	if (s.catalogue) rest.catalogue = s.catalogue;
	if (s.tags.length) rest.tags = s.tags;
	// Always, so the copy has its own, not Preferences' defaults a new one gets.
	rest.author = s.author;
	rest.licence = s.licence;
	rest.copyright = s.copyright;
	if (s.tools.length) rest.tools = s.tools;
	if (!Object.keys(rest).length) return made;
	try {
		const done = await api<SkillAsset>(`/api/skills/${encodeURIComponent(skillId(made.key))}`, { method: 'PATCH', body: JSON.stringify(rest) });
		library.skills = library.skills.map((x) => (x.key === done.key ? done : x));
		return done;
	} catch (e) {
		report('error', `${e instanceof Error ? e.message : e}`);
	}
	return made;
}

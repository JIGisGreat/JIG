/* What started a run, as the engine says it, and in words. */

import { t } from '#lib/i18n/i18n.svelte.ts';

/** What started a run (docs/automation/triggers.md#sources): the user, an automation's trigger
    (or its Run Now), or another run's Run Workflow node. */
export type RunSource =
	| { kind: 'user' }
	| { kind: 'automation'; id: string; name: string; trigger: { id: string; kind: string } }
	| { kind: 'task'; id: string; title: string; list?: string }
	/** A chat's turn, or a data source (`data`) of a widget one of its messages shows (`name`). */
	| { kind: 'chat'; id: string; title: string; agent?: { key: string; name: string }; message?: string; widget?: string; name?: string; data?: string }
	| { kind: 'run'; run: string; workflow?: { id: string | null; name: string }; node?: string; label?: string }
	/** A dashboard's workflow form, or a widget's data source (`data`) placed there. */
	| { kind: 'dashboard'; id: string; name: string; placement: string; title: string; data?: string }
	/** A data source run from the Layout Editor's canvas; `widget` in a record from before F20d. */
	| { kind: 'layout'; id: string; name: string; source: string; data?: string }
	| { kind: 'widget'; id: string; name: string; source: string; data?: string }
	/** A marker playback passed (docs/editors/timeline.md#markers-that-run-workflows): the sequence's name, the marker's in `title`. */
	| { kind: 'sequence'; path: string; name: string; marker: string; title: string }
	/** An MCP client's call to JIG's MCP server (docs/ai/mcp/jig-as-a-server.md): its token's name. */
	| { kind: 'mcp'; client: string; tool: string; token?: string };

/** A run's source in a few words: "Morning summary (schedule)", "“Caller” › Run Workflow". */
export function sourceText(s: RunSource | undefined): string | null {
	if (!s || s.kind === 'user') return null;
	if (s.kind === 'automation') {
		const how = s.trigger.kind === 'manual' ? t('Run Now') : s.trigger.kind === 'startup' ? t('at start-up') : s.trigger.kind;
		return t('{name} ({how})', { name: s.name, how });
	}
	if (s.kind === 'task') return t('the task “{title}”', { title: s.title });
	if (s.kind === 'sequence') return t('the marker “{title}” in “{name}”', { title: s.title, name: s.name });
	if (s.kind === 'mcp') return t('{client} through MCP', { client: s.client });
	const within = (place: string, part: string | undefined) => (part ? `${place} › ${part}` : place);
	if (s.kind === 'chat' && s.widget) return t('“{name}” in the chat “{title}”', { name: within(s.name ?? '', s.data), title: s.title });
	if (s.kind === 'chat') return t('the chat “{title}”', { title: s.title });
	if (s.kind === 'dashboard') return t('“{title}” on “{name}”', { title: within(s.title, s.data), name: s.name });
	if (s.kind === 'layout' || s.kind === 'widget') return t('the widget “{name}”', { name: within(s.name, s.data) });
	return s.workflow ? t('“{name}”', { name: within(s.workflow.name, s.label) }) : within(t('a workflow'), s.label);
}


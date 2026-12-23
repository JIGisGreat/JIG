/* What was done for a task (docs/editors/task.md#chats-and-runs): the chats whose agents worked on
   it, and the runs that did it or changed it, gathered from its history and its links. Chats'
   titles are the chat store's (`chatTitle`). */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { changeText, type Task } from './tasks.svelte.ts';

/** Who changed a task, as the engine records it (docs/architecture/logging.md). */
interface By {
	kind?: string;
	text?: string;
	run?: string;
	workflow?: { id?: string; name?: string };
	source?: { kind?: string; id?: string; title?: string; agent?: { key?: string; name?: string } };
}

export interface ChatWork {
	id: string;
	/** The agent's name, when a change it made says. */
	agent?: string;
	/** When it last did something to the task; 0 when only a link says so. */
	at: number;
	/** What it changed, newest first. */
	changes: string[];
}

export interface RunWork {
	id: string;
	name: string;
	at: number;
	/** queued, running, succeeded, failed or cancelled, for a run that did the task (Run). */
	status?: string;
	/** Where an agent's reply to the task went. */
	chat?: string;
	changes: string[];
}

/** The chats and runs in a task's history and links, newest first. A chat's turns are its chat's,
    not runs of their own. */
export function workOf(tk: Task): { chats: ChatWork[]; runs: RunWork[] } {
	const chats = new Map<string, ChatWork>();
	const runs = new Map<string, RunWork>();
	const chat = (id: string, at: number) => {
		let c = chats.get(id);
		if (!c) chats.set(id, (c = { id, at, changes: [] }));
		c.at = Math.max(c.at, at);
		return c;
	};
	const run = (id: string, name: string, at: number) => {
		let r = runs.get(id);
		if (!r) runs.set(id, (r = { id, name, at, changes: [] }));
		r.at = Math.max(r.at, at);
		return r;
	};
	for (const h of tk.history) {
		const by = (h.by ?? {}) as By;
		if (h.run) {
			const named = h.said?.values?.name;
			const r = run(h.run, typeof named === 'string' ? named : (/^Ran “(.+?)”/.exec(h.text)?.[1] ?? t('A run')), h.at ?? 0);
			r.status = h.status;
			if (h.chat) chat((r.chat = h.chat), h.at ?? 0);
		} else if (by.kind === 'run' && by.source?.kind === 'chat' && by.source.id) {
			const c = chat(by.source.id, h.at);
			c.agent ??= by.source.agent?.name;
			c.changes.push(changeText(h));
		} else if (by.kind === 'run' && by.run) {
			run(by.run, by.workflow?.name ?? t('A workflow'), h.at).changes.push(changeText(h));
		}
	}
	for (const l of tk.links) {
		if (l.kind === 'chat') chat(l.target, 0);
		else if (l.kind === 'run') run(l.target, l.label || t('A run'), 0);
	}
	const newest = <T extends { at: number }>(m: Map<string, T>) => [...m.values()].sort((a, b) => b.at - a.at);
	return { chats: newest(chats), runs: newest(runs) };
}

const RUN_STATES: Record<string, { icon: string; colour: string; label: string }> = {
	queued:    { icon: 'lucide:clock', colour: 'var(--colour-text-tertiary)', get label() { return t('Queued'); } },
	running:   { icon: 'lucide:loader', colour: 'var(--colour-primary)', get label() { return t('Running'); } },
	succeeded: { icon: 'lucide:circle-check', colour: 'var(--colour-feedback-success)', get label() { return t('Succeeded'); } },
	failed:    { icon: 'lucide:circle-x', colour: 'var(--colour-feedback-error)', get label() { return t('Failed'); } },
	cancelled: { icon: 'lucide:circle-slash', colour: 'var(--colour-text-tertiary)', get label() { return t('Cancelled'); } },
	// An automation's that didn't start: JIG was off, or its last run hadn't finished.
	missed:    { icon: 'lucide:circle-dashed', colour: 'var(--colour-text-tertiary)', get label() { return t('Missed'); } },
	skipped:   { icon: 'lucide:skip-forward', colour: 'var(--colour-text-tertiary)', get label() { return t('Skipped'); } }
};

/** How a run's status is shown: its icon, colour and name; a change with no run's status, as
    changed. */
export const runState = (s?: string) => RUN_STATES[s ?? ''] ?? { icon: 'lucide:workflow', colour: 'var(--colour-text-secondary)', label: t('Changed it') };

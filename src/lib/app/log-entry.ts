/* What the engine's log holds, and who a change is by: the types `engine.svelte.ts` follows on
   its event socket and re-exports (docs/architecture/logging.md#activity-records). */

import type { QueueStatus } from './queue-run.ts';
import type { RunSource } from './run-source.ts';

export type LogLevel = 'info' | 'warning' | 'error' | 'result';

export interface LogOutput {
	id: string;
	name: string;
	type: string | null;
	value: unknown;
}

/** Who made a change or wrote an entry (docs/architecture/logging.md#activity-records). */
export interface Cause {
	kind: 'user' | 'run' | 'outside';
	/** "you", “Workflow” › Node, or "outside JIG" (docs/architecture/file-watching.md#how). */
	text: string;
	/** The editor tab, for the user's changes. */
	client?: string;
	run?: string;
	workflow?: { id: string | null; name: string };
	node?: string;
	label?: string;
	/** What started the run, when it wasn't the user: a chat names its agent. */
	source?: RunSource;
}

export interface LogEntry {
	/** Unique in the log: `e<seq>` for the engine's entries, `l<n>` for the editor's. */
	key: string;
	/** Seconds since the epoch. */
	time: number;
	level: LogLevel;
	message: string;
	/** Who added it: `editor`, or the engine's logger name. */
	source?: string;
	workflow?: { id: string | null; name: string };
	run?: string;
	/** Engine path of the node it's about, and the node's name. */
	node?: string;
	label?: string;
	/** A run's results (level `result`). */
	outputs?: LogOutput[];
	/** The workflow has no Output node, so there were no results to show. */
	no_output_node?: boolean;
	/** Who did it, for changes to the user's data and messages from workflows. */
	by?: Cause;
	/** More text, such as a traceback. */
	detail?: string;
	/** On a run's finished, failed or cancelled entry: its nodes can be shown. */
	outcome?: QueueStatus;
	/** What started the run it's about, when it wasn't the user. */
	origin?: RunSource;
	/** An automation it's about. */
	automation?: { id: string; name?: string };
	/** A tool call waiting for the user's answer that it's about. */
	approval?: string;
	/** Shown as a toast too (an automation's failures, docs/automation/automations.md#runs). */
	notify?: boolean;
	/** A calendar event's reminder it is (docs/communication/calendar/reminders.md#reminders): shown by
	    `onReminder`'s listener, with Open, rather than as a plain toast. */
	reminder?: Reminder;
	/** The security log's kind: an entry of it, which only Info's Security source shows
	    (docs/architecture/safeguards/automated-attacks.md#the-security-log). */
	security?: string;
}

export interface Reminder {
	event: string;
	title: string;
	calendar: string;
	/** Its start as written: a date for an all-day event. */
	start: string;
	/** When a timed one starts, with its offset. */
	start_at: string | null;
	all_day: boolean;
	location: string;
	/** It passed while JIG wasn't running, and its event hasn't ended. */
	missed: boolean;
}

/** The engine's refusals, read the same way by every request. */

import { locale, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { shown, type Key } from '#lib/i18n/translate.ts';
import { listOf } from '#lib/utils/list.ts';
import { dateTimeOf, timeOf } from './time-of-day.ts';

/** A refusal from the engine: its message, and for one the user can answer (a name that's
    taken, a wrong passphrase) its code and what came with it. */
export class ApiError extends Error {
	constructor(message: string, readonly status: number, readonly code: string | null = null, readonly info: Record<string, unknown> = {}) {
		super(message);
	}
}

/** An engine's message as a refusal or a failed run sends it beside its English: the id, the
    values for it, and for a node's error in a zone's pass, the passes, outermost first. One with
    plural forms gives its English plural too, `n` among its values picking the form. */
export interface EngineMessage {
	id?: unknown;
	plural?: unknown;
	/** Where its English means two things: the catalogue key's context, `engine-<context>`. */
	context?: unknown;
	values?: Record<string, EngineValue>;
	passes?: number[];
}

/** A list of the engine's, "a, b and c" (`or`: "a, b or c"). */
export interface EngineList {
	list: EngineValue[];
	or?: boolean;
}

/** A message's value: text, or words of the engine's own (a message, a list of them), or a day
    and time on the clock (`{date: '2026-11-03T09:00'}`), a time of day (`{time: '08:00'}`), or a
    number to format (`{number: 50001}`), each shown in the language
    (docs/architecture/i18n/engine.md#the-engines-messages). */
export type EngineValue = string | number | EngineMessage | EngineList | { date: string } | { time: string } | { number: number };

/** How a message is looked up: a refusal's `rpt.engine`, or `t.engine` for the interface's. */
type EngineCall = (id: Key, values?: Record<string, string>, context?: string | null) => string;

function valueText(v: unknown, call: EngineCall): string {
	if (v && typeof v === 'object') {
		const o = v as Record<string, unknown>;
		if (typeof o.number === 'number') return shown(o.number, locale());
		if (Array.isArray(o.list)) return listOf(o.list.map((x) => valueText(x, call)), !!o.or);
		if (typeof o.date === 'string') {
			const d = new Date(o.date);
			return dateTimeOf(d, locale(), { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
		}
		if (typeof o.time === 'string') {
			// A time of day, "08:00", as the language writes one ("8:00 a.m.", "08 h 00").
			const [h, m] = o.time.split(':').map(Number);
			return timeOf(new Date(2000, 0, 1, h || 0, m || 0), locale());
		}
		if (typeof o.id === 'string') {
			const values: Record<string, string> = {};
			for (const [k, x] of Object.entries((o.values ?? {}) as Record<string, unknown>)) values[k] = valueText(x, call);
			return call(typeof o.plural === 'string' ? [o.id, o.plural] : o.id, values, typeof o.context === 'string' ? o.context : undefined);
		}
	}
	return v == null ? '' : String(v);
}

/** A run's error as the engine sends it: its English, its node, and its message. */
export interface RunError {
	message: string;
	node?: string;
	said?: EngineMessage;
}

/** What the engine said, translated from its message when it came with one
    (docs/architecture/i18n/engine.md#the-engines-messages), else its English as it came: a message,
    or a list of them (an automation's triggers). `call` is `t.engine` for what the interface shows
    (a trigger in words, a task's history), a refusal's `rpt.engine` otherwise. */
export function engineText(english: string, said?: EngineMessage | EngineList | null, call: EngineCall = rpt.engine): string {
	if (said && 'list' in said && Array.isArray(said.list)) return valueText(said, call);
	const message = said as EngineMessage | null | undefined;
	if (typeof message?.id !== 'string') return english;
	let text = valueText(message, call);
	for (const pass of message.passes ?? []) text = rpt('{error}, in pass {pass}', { error: text, pass });
	return text;
}

/** What can't run and why, as the engine says of a target (a task's, a dashboard's, a widget's, an
    automation's, an agent's behaviour): its English, and its message beside it. */
export interface Missing {
	missing?: string;
	missing_said?: EngineMessage | null;
}

/** Why a target can't run, translated; empty when it can. */
export const missingText = (target: Missing | null | undefined): string => (target?.missing ? engineText(target.missing, target.missing_said, t.engine) : '');

/** An error kept with what failed (a run that couldn't start, a sync, a download, a file that
    can't be read): its English, and its message beside it. */
export interface KeptError {
	error?: string | null;
	error_said?: EngineMessage | null;
}

/** A kept error, translated (`call` as `engineText`'s); empty when there's none. */
export const errorText = (kept: KeptError | null | undefined, call: EngineCall = t.engine): string => (kept?.error ? engineText(kept.error, kept.error_said, call) : '');

let onSignedOut: (setup: boolean) => void = () => {};

/** What a 401 without a session does: the account registers it, showing the sign-in page in
    place of the window (docs/architecture/sign-in/signing-in.md#signing-in). */
export function setSignedOutHandler(fn: (setup: boolean) => void): void {
	onSignedOut = fn;
}

/** The error a response that isn't ok stands for; `body` when it's been read already. */
export async function failure(res: Response, body?: unknown): Promise<ApiError> {
	if (body === undefined) body = await res.json().catch(() => null);
	const answer = body as { signed_in?: boolean; setup?: boolean } | null;
	if (res.status === 401 && answer?.signed_in === false) onSignedOut(!!answer.setup);
	const { detail, message } = (body ?? {}) as { detail?: string | { message?: unknown; code?: string }; message?: EngineMessage };
	// Translated from its id and values when it came with them
	// (docs/architecture/i18n/engine.md#the-engines-messages).
	const said = (english: string) => engineText(english, message);
	if (typeof detail === 'string') return new ApiError(said(detail), res.status);
	if (typeof detail?.message === 'string') return new ApiError(said(detail.message), res.status, detail.code ?? null, detail);
	return new ApiError(detail ? JSON.stringify(detail) : `engine responded ${res.status}`, res.status);
}

/** An error's message, to show. */
export const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

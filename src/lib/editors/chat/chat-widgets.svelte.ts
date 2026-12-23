/* Widgets in a chat's messages (docs/editors/chat/widgets.md): what each one draws, and its
   instance, a scope per message and widget kept for the session, its data sources run through
   the chat; and its answers (docs/editors/chat/widgets.md#answering), an event it marks sending its
   outputs' values, with its controls' values kept to show what was sent. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { runEnded } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { controls, dropScopes, findLayout, fired, touched, WidgetInstance, type LayoutInfo, type Starter } from '#lib/editors/layout/layouts.svelte.ts';
import { convert } from '#lib/editors/layout/values.ts';
import type { ChatMessage, ChatWidget } from './types.ts';

/** How wide a widget is drawn in a message: its width in a dashboard's cells, each this many
    rem with the gap between them, as a dashboard of twelve columns about 72rem wide has them. */
const CELL = 5.5;
const GAP = 0.5;

export const widgetWidth = (w: LayoutInfo): string => `${w.w * CELL + (w.w - 1) * GAP}rem`;

/** A layout kept in a message, as the editor's own layouts are drawn: it's no file, no asset
    and in no project of the user's. */
const kept = new Map<string, LayoutInfo>();

function keptLayout(scope: string, doc: Record<string, unknown>): LayoutInfo {
	let got = kept.get(scope);
	if (!got) {
		got = { ...(doc as unknown as LayoutInfo), key: '', asset: false, tags: [], author: '', licence: '', copyright: '', updated: '', project: null, catalogue: null };
		kept.set(scope, got);
	}
	return got;
}

/** What a message's widget draws: its own layout, or the saved one as it's known now. */
export function chatWidgetLayout(chat: string, message: string, item: ChatWidget): LayoutInfo | undefined {
	return item.layout ? keptLayout(scopeOf(chat, message, item.id), item.layout) : findLayout(item.widget);
}

const scopeOf = (chat: string, message: string, widget: string) => `chat:${chat}/${message}/${widget}`;

const instances = new Map<string, WidgetInstance>();

/** A message's widget's instance, shared by every area showing the chat: its parameters the
    message's, its runs through the chat, which runs only what the saved message names. */
export function chatWidgetInstance(chat: string, message: string, item: ChatWidget): WidgetInstance {
	const scope = scopeOf(chat, message, item.id);
	let inst = instances.get(scope);
	if (inst) return inst;
	const def = () => chatWidgetLayout(chat, message, item);
	const base = `/api/chats/${chat}/messages/${message}/widgets/${item.id}/sources`;
	const starter: Starter = (source, inputs, manual, path) => ({
		path: `${base}/${encodeURIComponent(source)}/run`,
		body: { inputs, manual, ...(path?.length ? { path } : {}) },
		place: { key: scope, name: def()?.name || t('Widget') }
	});
	inst = new WidgetInstance(def, () => item.params ?? {}, scope, () => starter);
	instances.set(scope, inst);
	return inst;
}

/** A chat deleted: its messages' widgets go with it. */
export function dropChatWidgets(chat: string): void {
	const mine = (scope: string) => scope.startsWith(`chat:${chat}/`);
	for (const scope of [...kept.keys()]) if (mine(scope)) kept.delete(scope);
	for (const scope of [...instances.keys()]) if (mine(scope)) instances.delete(scope);
	dropScopes(mine);
}

// ── Answers ──────────────────────────────────────────────────────────────────

/** The answers among a chat's messages shown, the latest for each widget, by
    `<message>/<widget>`. */
export function answersIn(messages: ChatMessage[]): Map<string, ChatMessage> {
	const out = new Map<string, ChatMessage>();
	for (const m of messages) if (m.answer) out.set(`${m.answer.message}/${m.answer.widget}`, m);
	return out;
}

/** A widget's outputs' values now, by id, converted to their types; unbound ones give nothing. */
export function outputsOf(inst: WidgetInstance): Record<string, unknown> {
	const out: Record<string, unknown> = {};
	for (const o of inst.def?.outputs ?? []) {
		const v = o.value ? convert(inst.value(o.value), o.type) : undefined;
		if (v !== undefined) out[o.id] = $state.snapshot(v);
	}
	return out;
}

/** A widget's controls' values set, its own ("") and those of the widgets inside it, by scope. */
export function controlsOf(scope: string): Record<string, Record<string, unknown>> {
	const out: Record<string, Record<string, unknown>> = {};
	for (const [at, vs] of Object.entries(controls)) {
		if (at === scope || at.startsWith(`${scope}/`)) out[at.slice(scope.length + 1)] = JSON.parse(JSON.stringify(vs));
	}
	return out;
}

/** Show a widget's controls as an answer kept them. */
export function restoreControls(scope: string, kept: Record<string, Record<string, unknown>>): void {
	for (const at of Object.keys(controls)) if (at === scope || at.startsWith(`${scope}/`)) delete controls[at];
	for (const at of Object.keys(touched)) if (at === scope || at.startsWith(`${scope}/`)) delete touched[at];
	for (const [at, vs] of Object.entries(kept)) controls[at ? `${scope}/${at}` : scope] = JSON.parse(JSON.stringify(vs));
}

/** What sends a widget's answer, by its scope: the one drawn last, so a chat in two areas sends
    once. */
const answering = new Map<string, { inst: WidgetInstance; send: (event: string) => void }>();

/** Send a widget's answers while it's drawn: call from an `$effect`, which the returned function
    ends. */
export function answerFrom(inst: WidgetInstance, send: (event: string) => void): () => void {
	const mine = { inst, send };
	answering.set(inst.scope, mine);
	return () => {
		if (answering.get(inst.scope) === mine) answering.delete(inst.scope);
	};
}

// A control's event the widget marks, the user's own, answers.
fired.add((scope, component, event) => {
	const a = answering.get(scope);
	for (const e of a?.inst.def?.events ?? []) if (e.component === component && e.event === event) a?.send(e.id);
});

// So does a data source's run the user asked for, finishing.
runEnded.add((key, r, manual) => {
	if (!manual || r.status !== 'succeeded') return;
	const [scope, source] = key.split('#');
	const a = answering.get(scope);
	for (const e of a?.inst.def?.events ?? []) if (e.source === source) a?.send(e.id);
});

/* An open chat (./chats.svelte.ts): its messages, loaded a page at a time, and the turn running
   in it, followed live from its run's events (docs/editors/chat/chat-editor.md#activity). */

import { socketProtocols } from '#lib/app/account/session-key.ts';
import { engine } from '#lib/app/engine.svelte.ts';
import { nodeLabel } from '#lib/graph/registry.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { engineText } from '#lib/app/errors.ts';
import { approvals, loadApprovals } from './approvals.svelte.ts';
import { toolLabel } from './tool-label.ts';
import type { ChatMessage, ChatSummary, Turn } from './types.ts';

/** A turn's thinking: one node's as it is, several under each one's name, as the engine saves it
    (`_thinking` in `engine/jig/operations/turn_events.py`). */
function thinkingOf(thoughts: Record<string, string>, labels: Record<string, string>): string {
	const parts = Object.entries(thoughts);
	if (parts.length <= 1) return parts[0]?.[1] ?? '';
	return parts.map(([n, text]) => `**${labels[n] ? t.node(labels[n]) : n}**\n\n${text}`).join('\n\n');
}

/** What a turn's other nodes wrote, each under its name, as the engine saves it (`_written`). */
function writtenOf(texts: Record<string, string>, reply: string | null, labels: Record<string, string>): string {
	return Object.entries(texts)
		.filter(([n, text]) => n !== reply && text.trim())
		.map(([n, text]) => `**${labels[n] ? t.node(labels[n]) : n}**\n\n${text}`)
		.join('\n\n');
}

const PAGE = 200;

/** How many messages a page has: the summaries placed among them aren't counted. */
const said = (listed: ChatMessage[]) => listed.filter((m) => !m.summary).length;

export class OpenChat {
	id: string;
	chat = $state<ChatSummary | null>(null);
	messages = $state<ChatMessage[]>([]);
	/** Earlier messages haven't been loaded. */
	more = $state(false);
	turn = $state<Turn | null>(null);
	loaded = $state(false);
	/** It couldn't be read: deleted, or the database is away. */
	error = $state<string | null>(null);
	/** Questions waiting in this chat. */
	approvals = $derived(approvals.list.filter((a) => a.chat === this.id));
	private socket: WebSocket | null = null;

	constructor(id: string) {
		this.id = id;
	}

	async load(): Promise<void> {
		try {
			const res = await fetch(`/api/chats/${encodeURIComponent(this.id)}?limit=${PAGE}`);
			if (!res.ok) {
				const detail = (await res.json().catch(() => null))?.detail;
				throw new Error(typeof detail === 'string' ? detail : `engine responded ${res.status}`);
			}
			const body = (await res.json()) as ChatSummary & {
				messages_list: ChatMessage[];
				turn: { run: string; reply_node: string | null; quiet?: string[]; status: string } | null;
			};
			const { messages_list, turn, ...chat } = body;
			this.chat = chat;
			this.messages = messages_list;
			this.more = (chat.messages ?? 0) > said(messages_list);
			this.error = null;
			// A turn whose reply is saved is done, and so is one that's ended once the engine
			// has let the chat go (its save failed); one still running is followed.
			const ended = this.turn && this.turn.status !== 'queued' && this.turn.status !== 'running';
			if (this.turn && (messages_list.some((m) => m.run === this.turn!.run) || (ended && !chat.running))) this.endTurn();
			if (turn && !this.turn) this.follow(turn.run, turn.reply_node, turn.quiet);
		} catch (e) {
			this.error = e instanceof Error ? e.message : String(e);
		} finally {
			this.loaded = true;
		}
	}

	/** The messages before those loaded. */
	async earlier(): Promise<void> {
		const first = this.messages[0];
		if (!first) return;
		const res = await fetch(`/api/chats/${encodeURIComponent(this.id)}?limit=${PAGE}&before=${first.seq}`);
		if (!res.ok) return;
		const body = (await res.json()) as { messages_list: ChatMessage[] };
		this.messages = [...body.messages_list, ...this.messages];
		this.more = said(body.messages_list) >= PAGE;
	}

	/** Follow a turn's run: its reply as it's written, and each step. */
	follow(run: string, reply_node: string | null, quiet: string[] = []): void {
		this.socket?.close();
		this.turn = {
			run, reply_node, quiet, status: 'queued', text: '', thinking: '', written: '', texts: {}, thoughts: {}, labels: {},
			steps: [], current: t('Waiting…'), started: Date.now()
		};
		const proto = location.protocol === 'https:' ? 'wss' : 'ws';
		const ws = new WebSocket(`${proto}://${location.host}/api/runs/${run}`, socketProtocols());
		this.socket = ws;
		ws.onmessage = (m) => this.event(JSON.parse(m.data));
		ws.onclose = () => {
			if (this.socket === ws) this.socket = null;
		};
	}

	private event(e: Record<string, any>): void {
		const turn = this.turn;
		if (!turn) return;
		// JIG's own naming call isn't the turn's (`_heard` in `engine/jig/operations/turn_events.py`).
		if (e.node && turn.quiet.some((q) => String(e.node).startsWith(`${q}/`))) return;
		switch (e.type) {
			case 'run_started': {
				turn.status = 'running';
				// A turn followed again (after a reload) started when its run did.
				const run = engine.queue.find((r) => r.id === turn.run);
				turn.started = run?.started_at ? run.started_at * 1000 : Date.now();
				turn.current = t('Thinking…');
				break;
			}
			case 'node_started':
				if (e.label) turn.labels[e.node] = e.label;
				// A node inside a tool: "Working on it: Save Text".
				if (e.label && turn.reply_node && String(e.node).startsWith(`${turn.reply_node}/`)) turn.current = t('Working on it: {node}', { node: nodeLabel(e.node_type, e.label) });
				break;
			case 'node_stream':
				if (e.channel === 'thinking') {
					turn.thoughts[e.node] = (turn.thoughts[e.node] ?? '') + e.text;
					turn.thinking = thinkingOf(turn.thoughts, turn.labels);
					turn.current = t('Thinking…');
				} else {
					// Only the reply's node writes in the chat; the others' text is the turn's, in
					// the sidebar with the thinking (docs/editors/chat/chat-editor.md#activity).
					turn.texts[e.node] = (turn.texts[e.node] ?? '') + e.text;
					if (e.node === turn.reply_node) {
						turn.text = turn.texts[e.node];
						turn.current = t('Writing…');
					} else {
						turn.written = writtenOf(turn.texts, turn.reply_node, turn.labels);
					}
				}
				break;
			case 'tool_call':
				// What the reply's node wrote before a call isn't the reply.
				if (e.node === turn.reply_node) {
					turn.texts[e.node] = '';
					turn.text = '';
				}
				turn.steps = [
					...turn.steps,
					{ node: e.node, node_label: turn.labels[e.node], call: e.call, tool: e.tool, label: e.label, label_said: e.label_said, kind: e.kind, arguments: e.arguments, side_effects: e.side_effects ?? [] }
				];
				turn.current = t('Using {tool}…', { tool: toolLabel({ label: String(e.label), kind: e.kind, label_said: e.label_said }) });
				break;
			case 'tool_result':
				turn.steps = turn.steps.map((s) =>
					s.node === e.node && s.call === e.call ? { ...s, ok: e.ok, error: e.error, error_said: e.error_said, denied: e.denied, result: e.result, duration_ms: e.duration_ms } : s
				);
				turn.current = t('Thinking…');
				break;
			case 'approval':
				turn.current = t('Waiting for your approval');
				void loadApprovals();
				break;
			case 'approval_answered':
				turn.steps = turn.steps.map((s) => (s.node === e.node && s.call === e.call ? { ...s, approval: e.answer } : s));
				void loadApprovals();
				break;
			case 'node_error':
				turn.error = engineText(e.message, e.said);
				break;
			case 'done':
				turn.status = e.status;
				turn.current = e.status === 'succeeded' ? t('Done') : e.status === 'cancelled' ? t('Stopped') : t('Failed');
				if (e.error?.message) turn.error = engineText(e.error.message, e.error.said);
				this.socket?.close();
				// The reply is saved just after; a little later, read it whatever happened.
				setTimeout(() => void this.load(), 1500);
				break;
		}
	}

	/** A turn is under way: running, or ended and its reply not saved and shown yet. The engine
	    holds the chat until the reply is saved (`_turn_done` in `engine/jig/operations/turns.py`),
	    so a message sent before then would be refused. */
	get busy(): boolean {
		return this.turn !== null;
	}

	endTurn(): void {
		this.socket?.close();
		this.socket = null;
		this.turn = null;
	}
}

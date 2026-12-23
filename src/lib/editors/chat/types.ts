/* What the engine says of chats (./chats.svelte.ts): a chat, its messages, a turn's steps and
   the questions waiting for the user. */

import type { EngineMessage } from '#lib/app/errors.ts';

export interface ChatSummary {
	id: string;
	title: string;
	/** Its agent's key. */
	agent: string;
	agent_name?: string | null;
	created: string;
	updated: string;
	pinned: boolean;
	temporary: boolean;
	running?: boolean;
	messages?: number;
	/** The branch shown (docs/ai/context.md#branches). */
	branch?: string | null;
	/** The folder it's filed in. */
	folder?: string | null;
	/** Its own picture, a file name in its folder, shown over its agent's (`chatPictureUrl`). */
	background?: string | null;
	/** How it's shown: 0–100 % and 0–40 px. */
	background_dim?: number;
	background_blur?: number;
	/** The project its turns run in, a key; null for none (docs/library/projects.md#runs-carry-their-project). */
	project?: string | null;
}

/** A folder chats are filed in (docs/editors/chat/chats-list.md): nested by `parent`. */
export interface ChatFolder {
	id: string;
	name: string;
	parent: string | null;
}

/** One tool call in a turn, as its activity shows it. */
export interface Step {
	node: string;
	/** What the node that called it is called, for a behaviour with several agents. */
	node_label?: string;
	call: string;
	tool: string;
	label: string;
	label_said?: EngineMessage;
	kind: string;
	arguments?: Record<string, unknown>;
	side_effects: string[];
	ok?: boolean;
	error?: string;
	error_said?: EngineMessage;
	denied?: boolean;
	result?: unknown;
	duration_ms?: number;
	/** How it was allowed: the user's answer, "never ask", "no side effects", "timeout"… */
	approval?: string;
}

export interface Activity {
	duration_ms: number | null;
	steps: Step[];
	thinking?: boolean;
}

export interface ChatMessage {
	id: string;
	seq: number;
	at: string;
	role: 'user' | 'assistant' | 'tool' | 'system';
	content: string;
	thinking?: string;
	/** What the turn's other nodes wrote, under their names
	 * (docs/editors/chat/chat-editor.md#activity). */
	written?: string;
	tool_calls?: unknown[];
	tool_name?: string;
	/** Its pictures, image references
	 * (docs/ai/models/replies-and-embeddings.md#images-in-messages). */
	images?: string[];
	/** The files attached to it, paths from the files folder or whole
	 * (docs/editors/chat/composer.md#files). */
	files?: string[];
	/** The run that wrote it. */
	run?: string;
	status?: 'done' | 'failed' | 'cancelled';
	error?: string;
	error_said?: EngineMessage;
	activity?: Activity;
	/** Its branch, and on a branch's first message with others beside it, their branches, its
	    own among them, in the order they were made (docs/ai/context.md#branches). */
	branch?: string | null;
	versions?: string[];
	/** On a reply: the behaviour's own outputs for this turn (docs/ai/agents/behaviours.md). */
	outputs?: TurnOutput[];
	/** The widgets it shows (docs/editors/chat/widgets.md). */
	widgets?: ChatWidget[];
	/** On a summary, placed after the last message it covers: the ids it covers, messages and
	    earlier summaries (docs/ai/context.md#summaries). Its `seq` is that message's. */
	summary?: { covers: string[] };
	/** On the user's answer to a widget (docs/editors/chat/widgets.md#answering). */
	answer?: WidgetAnswer;
}

/** What a user's message answers: a widget a message shows, the event that sent it, and its
    controls' values as they were, by scope ("" its own, else the path to a widget inside it). */
export interface WidgetAnswer {
	message: string;
	widget: string;
	event: string;
	controls: Record<string, Record<string, unknown>>;
}

/** A widget a message shows: a saved one by its key (`widget`), or a layout document kept in the
    message (`layout`), with its parameters' values by id and an id of its own there. */
export interface ChatWidget {
	id: string;
	widget?: string;
	layout?: Record<string, unknown>;
	params: Record<string, unknown>;
	/** The agent that made its layout, which decides what it runs by itself
	    (docs/editors/chat/widgets.md#what-a-widget-runs). */
	agent?: string;
	/** The layout Keep as Widget made of its own, by key; the message still shows its copy
	    (docs/editors/chat/widgets.md#keeping-one). */
	kept?: string;
}

/** One of a behaviour's own outputs, as a reply keeps it. */
export interface TurnOutput {
	id: string;
	name: string;
	type: string | null;
	value: unknown;
}

/** A tool call waiting for the user (`GET /api/approvals`). */
export interface ApprovalInfo {
	id: string;
	run: string | null;
	node: string;
	call: string;
	tool: { key: string; label: string; kind: string; side_effects: string[] };
	arguments: Record<string, unknown>;
	/** What the call would read that it asks before reading (docs/ai/tools/asking-before-reading.md):
	 *  a path outside the files folder, a secret variable's value, or a web address on this
	 *  machine or the local network. Empty for a side effect. */
	reaches?: ({ kind: 'path'; path: string } | { kind: 'secret'; name: string } | { kind: 'address'; url: string; where: 'machine' | 'network' })[];
	/** What the chat or run has read from outside, which made it ask whatever the tool's setting
	 *  (docs/architecture/safeguards/untrusted-content.md). */
	read?: ReadOutside[];
	/** The places it would send to that the agent hasn't before (#new-places-ask). */
	sends?: ({ kind: 'address'; address: string } | { kind: 'host'; host: string })[];
	/** A limit on what goes out it would pass (docs/architecture/safeguards/what-goes-out.md):
	 *  a run paused, its tool the node (kind `limit`), answered Go On or Stop; or an agent's mail
	 *  to many recipients. */
	limit?: LimitMet | null;
	/** A picture that may show a real person, kept in what's made: asked whether they agreed
	 *  (docs/architecture/safeguards/generated-media.md#consent), its tool the node (kind
	 *  `consent`), answered Go On or Stop. `use` is Wan VACE's Reference Image or a video's Start
	 *  Image. */
	consent?: { use: 'reference' | 'start'; picture: string } | null;
	chat: string | null;
	agent: { key: string; name: string } | null;
	source: { kind: string; name?: string; title?: string; client?: string };
	asked: string;
	expires: string;
	can_always: boolean;
}

/** A limit on what goes out, as the engine describes it. */
export type LimitMet = (
	| { kind: 'refusals'; count: string; host: string }
	| { kind: 'hosts'; count: string }
	| { kind: 'failures'; count: string }
	| { kind: 'recipients'; count: string }
) & {
	/** `hour` when it's every run's count together over the last hour, not this run's. */
	within?: 'hour';
};

/** Something an agent read from outside JIG, as the engine describes it. */
export type ReadOutside =
	| { kind: 'page'; url: string }
	| { kind: 'search'; query: string }
	| { kind: 'mail'; from: string; subject: string }
	| { kind: 'mails'; count: string }
	| { kind: 'form'; form: string }
	| { kind: 'file'; path: string; url?: string; from?: string; subject?: string }
	| { kind: 'mcp'; server: string; tool: string }
	| { kind: 'event'; title: string }
	| { kind: 'events'; count: string }
	| { kind: 'contact'; name: string }
	| { kind: 'contacts'; count: string }
	| { kind: 'task'; title: string }
	| { kind: 'submissions'; site: string }
	| { kind: 'program'; program: string }
	| { kind: 'container'; container: string }
	| { kind: 'git'; remote: string }
	| { kind: 'mcp_tools'; server: string; list: string }
	| { kind: 'activity' }
	| { kind: 'notice'; from: string; title: string };

export type Answer = 'once' | 'chat' | 'always' | 'deny';

/** The turn being written: what the reply says so far and what the agent is doing. */
export interface Turn {
	run: string;
	/** The node whose text is the reply: the nearest Chat or Agent upstream of the Reply. */
	reply_node: string | null;
	/** The paths of JIG's own naming call (Name Chat) in it, whose nodes' events aren't the turn's. */
	quiet: string[];
	status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';
	/** The reply so far: what the reply's node wrote since its last tool call. */
	text: string;
	/** Every node's thinking, under its name when there's more than one (as the engine saves it). */
	thinking: string;
	/** What the other nodes wrote, under their names (as the engine saves it). */
	written: string;
	/** What each node wrote (the reply's since its last tool call), and thought, by path. */
	texts: Record<string, string>;
	thoughts: Record<string, string>;
	/** What each node that started is called. */
	labels: Record<string, string>;
	steps: Step[];
	/** The status line: what's happening now, in a few words. */
	current: string;
	/** When it started, for the time beside the line. */
	started: number;
	error?: string;
}

/** One turn as the Chat editor's sidebar shows it: a saved reply's or the one being written. */
export interface TurnView {
	/** Its reply's message id, or its run's id while it runs. */
	key: string;
	/** When it was answered (ISO), if it was. */
	at?: string;
	steps: Step[];
	run?: string;
	running: boolean;
	thinking: string;
	written: string;
	outputs: TurnOutput[];
}

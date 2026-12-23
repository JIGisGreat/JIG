/* Running a workflow: send it to the engine's queue, follow each run's event stream, and
   keep per-node status, preview values and Group Output results for the UI.

   One per open workflow. A workflow can have several runs in the queue
   (docs/graph/execution/run-queue.md); its nodes show the run that started most recently, and
   switch to the next one when it starts. A run waiting in the queue doesn't clear what's shown
   until then, unless nothing of this workflow is running. What a node got from an earlier run
   stays until a run reaches it again, so steps run one at a time can be compared. Nodes a run
   skipped (routes a switch didn't take, docs/graph/execution/running.md#lazy-inputs) are dimmed until
   the next run shows, or until `clearSkipped`. A live run (docs/graph/execution/caching-and-live-runs.md#live-runs) shows
   as it starts unless a run started by hand is showing, and says nothing as it starts or ends. */

import { socketProtocols } from '#lib/app/account/session-key.ts';
import { cancelQueued, engine, report } from '#lib/app/engine.svelte.ts';
import { dismiss, toast } from '#lib/state/toast.svelte.ts';
import { engineText, message } from '#lib/app/errors.ts';
import { sayInStatus } from '#lib/app/status-note.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { groupsOf, instanceStatus, issueText, refusal, started, toastDone, type MovedSeed, type NodeProgress, type NodeRunState, type NodeStream, type RunEvent, type RunOptions, type RunStatus } from './run-events.ts';
import { forgetResults, postRun, type Started } from './run-requests.ts';
import { previewed } from './images.svelte.ts';
import { previewedViewable } from './geometry.svelte.ts';
import { previewedMedia } from './media.svelte.ts';
import type { Issue, WorkflowDoc } from './types.ts';

export { issueText, type MovedSeed, type NodeRunState, type NodeStream, type RunOptions, type RunStatus } from './run-events.ts';

const SKIPPED: NodeRunState = { status: 'skipped' };

export class RunState {
	status = $state<RunStatus>('idle');
	/** The run shown on the nodes. */
	id = $state<string | null>(null);
	/** By engine path (`inst/inst/node`, docs/graph/execution/running.md#pipeline). See `statusOf` for
	    instances. */
	nodes = $state<Record<string, NodeRunState>>({});
	/** Preview path → value. Absent means the preview's source wasn't evaluated. */
	previews = $state<Record<string, unknown>>({});
	/** Engine path → live text, such as LLM tokens. Kept after the node finishes. */
	streams = $state<Record<string, NodeStream>>({});
	/** Engine path → progress of long work, while it runs. See `progressOf` for instances. */
	progress = $state<Record<string, NodeProgress>>({});
	/** Root Group Output values, by interface socket id. */
	outputs = $state<Record<string, unknown> | null>(null);
	issues = $state<Issue[]>([]);
	duration_ms = $state<number | null>(null);
	/** A viewer run (docs/graph/execution/running.md#previews-are-observers): the engine path of the
	    node it evaluated up to. */
	viewer = $state<string | null>(null);
	/** Run to Here: engine path → the outputs of a node run up to, by output id. */
	reached = $state<Record<string, Record<string, unknown>>>({});
	/** Engine paths the shown run skipped, with the group instances everything inside was
	    skipped in and the reroutes, Previews and outputs (`path:output`) their values would have
	    passed through: a set, so each node and link looks itself up. */
	skipped = $state.raw<ReadonlySet<string>>(new Set());

	/** How many of the shown run's required nodes (`run_started`) each group instance holds. */
	private held = new Map<string, number>();
	/** How many of those it skipped so far: each run inside it (a tool's) sends its own. */
	private left = new Map<string, number>();
	/** Open event streams, by run id: the shown run and any of ours still queued. */
	private sockets = new Map<string, WebSocket>();
	/** Viewer path of each run we submitted, to show it when the run starts. */
	private viewers = new Map<string, string | null>();
	/** Workflow name of each run we submitted, for its toasts. */
	private names = new Map<string, string>();
	/** Runs queued together (a count, docs/graph/execution/run-queue.md): each run's next,
	    followed once it ends, rather than a socket for each at once. */
	private after = new Map<string, string>();
	/** The toast saying each run started, taken down when it ends. */
	private startedToasts = new Map<string, string>();
	/** Our live runs, by id. */
	private lives = new Set<string>();
	/** What waits for a run to end (`ended`). */
	private endings = new Map<string, (() => void)[]>();

	/** The workflow's id, to find its runs in the queue. */
	private workflowId: () => string;
	/** The document to run, as it is now. */
	private document: () => WorkflowDoc;
	/** Write the seeds the engine moved back into the document, so the nodes show them. */
	private writeSeeds: (seeds: MovedSeed[]) => void;

	constructor(workflowId: () => string, document: () => WorkflowDoc, writeSeeds: (seeds: MovedSeed[]) => void) {
		this.workflowId = workflowId;
		this.document = document;
		this.writeSeeds = writeSeeds;
	}

	/** The shown run is under way (or about to be). */
	running = $derived(this.status === 'starting' || this.status === 'running');

	/** This workflow's runs waiting in the queue. */
	queued = $derived(engine.queue.filter((r) => r.workflow.id === this.workflowId() && r.status === 'queued'));

	/** How many runs queued with the shown one by a Runs count are still waiting or running, it
	    included, for Cancel All (docs/graph/execution/run-queue.md). */
	together = $derived.by(() => {
		const batch = engine.queue.find((r) => r.id === this.id)?.batch;
		return batch ? engine.queue.filter((r) => r.batch === batch && (r.status === 'queued' || r.status === 'running')).length : 0;
	});

	/** Status of the node at engine path `path`. A group instance has no status of its own,
	    so it takes the combined status of everything that ran inside it. */
	statusOf(path: string): NodeRunState | undefined {
		if (this.skipped.has(path)) return SKIPPED;
		const own = this.nodes[path];
		if (own) return own;
		return instanceStatus(Object.entries(this.nodes).filter(([p]) => p.startsWith(`${path}/`) && !this.skipped.has(p)).map(([, n]) => n));
	}

	/** Progress of the group instance at engine path `path`: its first node in progress, such
	    as a zone's passes. Other nodes read `progress` itself. */
	progressOf(path: string): NodeProgress | undefined {
		const own = this.progress[path];
		if (own) return own;
		for (const [p, progress] of Object.entries(this.progress)) if (p.startsWith(`${path}/`)) return progress;
		return undefined;
	}

	/** Compile errors on a node, matched by path or, for nodes outside the required set, by
	    group and node id. */
	issuesFor(path: string, group: string, node: string): Issue[] {
		return this.issues.filter(
			(i) => i.severity === 'error' && (i.path ? i.path === path : i.group === group && i.node === node)
		);
	}

	/** Show a different run (or none). Nodes that finished in earlier runs keep their results
	    (status, streamed text, Run to Here's outputs, previews) until it reaches them; errors
	    and the rest go. */
	private show(id: string | null, status: RunStatus, viewer: string | null): void {
		this.id = id;
		this.status = status;
		for (const [path, s] of Object.entries(this.nodes)) if (s.status !== 'done') delete this.nodes[path];
		this.progress = {};
		this.outputs = null;
		this.issues = [];
		this.duration_ms = null;
		this.viewer = viewer;
		this.clearSkipped();
	}

	/** The run left `paths` out: they go from the queued nodes into `skipped`, with each group instance
	    now skipped whole and what carries their values (`through`), counting only paths new to it. */
	private skip(paths: string[], through: string[]): void {
		const skipped = new Set(this.skipped);
		for (const path of through) skipped.add(path);
		for (const path of paths) {
			delete this.nodes[path];
			if (skipped.has(path)) continue;
			skipped.add(path);
			for (const group of groupsOf(path)) {
				const n = (this.left.get(group) ?? 0) + 1;
				this.left.set(group, n);
				if (this.held.get(group) === n) skipped.add(group);
			}
		}
		this.skipped = skipped;
	}

	/** `quiet`: on the nodes only, without toasts (a live run's). */
	private showIssues(issues: Issue[], quiet = false): void {
		this.issues = issues;
		for (const issue of issues) {
			if (issue.path && issue.severity === 'error') this.nodes[issue.path] = { status: 'error', message: issueText(issue) };
		}
		if (quiet) return;
		// The engine logs every issue; the toast points at the first.
		const said = refusal(issues);
		if (said) { toast.error(said); sayInStatus(said, true, 8000); } // the status bar would show the last run's success (QA-68)
		for (const w of issues.filter((i) => i.severity === 'warning')) toast.warning(issueText(w));
	}

	private handle(runId: string, event: RunEvent): void {
		// A live run doesn't take the nodes from a run started by hand while it's going.
		const byHand = this.running && !!this.id && !this.lives.has(this.id);
		if (event.type === 'run_started' && runId !== this.id && !(this.lives.has(runId) && byHand)) this.show(runId, 'running', this.viewers.get(runId) ?? null);
		if (event.type === 'done') {
			dismiss(this.startedToasts.get(runId) ?? ''); // no "Running…" 2 s after "finished"
			this.startedToasts.delete(runId);
			const next = this.after.get(runId);
			// Of runs queued together, the last says it finished; any can say it failed.
			if (this.lives.has(runId)) { /* a live run says nothing */ }
			else if (!next || event.status !== 'succeeded') toastDone(this.names.get(runId) ?? rpt('The workflow'), event);
			const viewer = this.viewers.get(runId) ?? null;
			this.close(runId);
			if (next) this.follow(next, viewer);
		}
		if (runId !== this.id) return;
		switch (event.type) {
			case 'run_started':
				this.status = 'running';
				this.held = new Map();
				for (const p of event.nodes) for (const g of groupsOf(p)) this.held.set(g, (this.held.get(g) ?? 0) + 1);
				for (const path of event.nodes) {
					this.nodes[path] = { status: 'queued' };
					delete this.streams[path];
				}
				break;
			case 'node_started':
				this.nodes[event.node] = { status: 'running' };
				// Run to Here's outputs stay while a reused result replaces them (`watch`).
				delete this.reached[event.node];
				break;
			case 'node_finished':
				this.nodes[event.node] = { status: 'done', duration_ms: event.duration_ms, cached: event.cached, stored: event.stored };
				delete this.progress[event.node];
				break;
			case 'node_stream': {
				if (!this.streams[event.node]) this.streams[event.node] = { text: '', thinking: '' };
				const s = this.streams[event.node];
				if (event.channel === 'thinking') s.thinking += event.text;
				else s.text += event.text;
				break;
			}
			case 'node_progress':
				this.progress[event.node] = { fraction: event.fraction, message: event.message, said: event.said };
				break;
			case 'zone_pass': {
				const pass = { pass: event.pass + 1, passes: event.passes };
				this.progress[event.node] = { fraction: event.pass / event.passes, message: event.message, said: event.said, pass };
				break;
			}
			case 'node_error':
				// Logged by the engine; the run's `done` toast reports it.
				this.nodes[event.node] = { status: 'error', message: engineText(event.message, event.said) };
				delete this.reached[event.node];
				break;
			case 'node_held':
				this.nodes[event.node] = { status: 'held' };
				break;
			case 'preview':
				this.previews[event.node] = event.value;
				previewed(event.value, event.node, this.names.get(runId) ?? '');
				previewedMedia(event.value, event.node, this.names.get(runId) ?? '');
				previewedViewable(event.value, event.node, this.names.get(runId) ?? '');
				break;
			case 'nodes_skipped':
				this.skip(event.nodes, event.through);
				break;
			case 'result':
				this.outputs = event.outputs;
				break;
			case 'node_outputs':
				this.reached[event.node] = event.outputs;
				break;
			case 'done':
				this.status = event.status;
				this.duration_ms = event.duration_ms;
				this.progress = {};
				// Nodes that never started or were stopped (a failed or cancelled run) go back to
				// idle. Their streamed text stays, so a cancelled reply can still be read.
				for (const [id, s] of Object.entries(this.nodes)) {
					if (s.status === 'queued' || s.status === 'running') delete this.nodes[id];
				}
				break;
		}
	}

	private close(runId: string): void {
		const ws = this.sockets.get(runId);
		this.sockets.delete(runId);
		this.viewers.delete(runId);
		this.names.delete(runId);
		this.after.delete(runId);
		this.lives.delete(runId);
		this.end(runId);
		ws?.close();
	}

	private end(runId: string): void {
		for (const f of this.endings.get(runId) ?? []) f();
		this.endings.delete(runId);
	}

	/** Resolves once a run this follows has ended, or at once if it isn't followed. */
	ended(runId: string): Promise<void> {
		if (!this.sockets.has(runId)) return Promise.resolve();
		return new Promise((resolve) => this.endings.set(runId, [...(this.endings.get(runId) ?? []), resolve]));
	}

	/** Compile the workflow and add a run of it to the engine's queue; the run's id (the first's,
	    of several), or undefined when none started. */
	async start({ inputs = {}, viewer, cache = 'off', count = 1, live }: RunOptions = {}): Promise<string | undefined> {
		if (onWall()) return void (live || report('info', rpt("Workflows can't be run from a wall display's node editor."), {}, 2500));
		// While one of ours runs, keep showing it; the new run shows when it starts, as a live
		// run always does.
		const busy = this.running || !!live;
		if (!busy) this.show(null, 'starting', viewer ?? null);
		const doc = this.document();
		let res: Started;
		try {
			res = await postRun({
				workflow: doc,
				inputs,
				...(viewer ? { viewer } : {}),
				cache,
				count,
				move_seeds: !live,
				...(live ? { live } : {}),
				// Their outputs come again from the run, where it reaches them.
				watch: Object.keys(this.reached).filter((p) => p !== viewer)
			});
		} catch (e) {
			if (!busy) this.status = 'failed';
			if (!live) report('error', rpt('The run didn\'t start: {error}', { error: message(e) }));
			return undefined;
		}
		if (!res.ok || !res.run) {
			if (busy) return void this.showIssues(res.issues, !!live);
			this.show(null, 'failed', viewer ?? null);
			this.showIssues(res.issues);
			return undefined;
		}
		if (res.seeds?.length) this.writeSeeds(res.seeds);
		if (!busy) {
			this.id = res.run;
			this.status = 'queued';
			if (res.issues.length) this.showIssues(res.issues);
		}
		const ids = res.runs ?? [res.run];
		if (live) {
			this.lives.add(res.run);
			this.follow(res.run, viewer ?? null);
			return res.run;
		}
		// Say it started (or is waiting), so the toast when it ends isn't a surprise.
		const ahead = engine.queue.filter((r) => !ids.includes(r.id) && (r.status === 'running' || r.status === 'queued')).length;
		const said = toast.info(started(doc.name, !!viewer, ids.length, ahead), 2000);
		for (const id of ids) this.names.set(id, doc.name), this.startedToasts.set(id, said);
		for (let i = 1; i < ids.length; i++) this.after.set(ids[i - 1], ids[i]);
		this.follow(ids[0], viewer ?? null);
		return ids[0];
	}

	/** Pick up a run of this workflow the engine still has, begun before a reload, so the header
	    offers Cancel (QA-63): only when nothing is shown yet. */
	resume(): void {
		if (this.status !== 'idle' || this.id || this.sockets.size) return;
		const run = engine.queue.find((r) => r.workflow.id === this.workflowId() && (r.status === 'running' || r.status === 'queued') && (!r.source || r.source.kind === 'user'));
		if (!run) return;
		this.id = run.id;
		this.status = run.status;
		this.names.set(run.id, run.workflow.name);
		this.follow(run.id, null);
	}

	private follow(runId: string, viewer: string | null): void {
		this.viewers.set(runId, viewer);
		const proto = location.protocol === 'https:' ? 'wss' : 'ws';
		const ws = new WebSocket(`${proto}://${location.host}/api/runs/${runId}`, socketProtocols());
		this.sockets.set(runId, ws);
		ws.onmessage = (m) => this.handle(runId, JSON.parse(m.data));
		ws.onclose = () => {
			if (!this.sockets.has(runId)) return;
			this.sockets.delete(runId);
			this.end(runId);
			if (runId === this.id && (this.status === 'running' || this.status === 'queued')) {
				this.status = 'failed';
				report('error', rpt('Lost connection to the engine during the run.'));
			}
		};
	}

	/** Stop dimming what the shown run skipped so far (docs/graph/execution/running.md#lazy-inputs). */
	clearSkipped(): void {
		this.skipped = new Set();
		this.left = new Map();
	}

	/** Forget cached results, and their marks on the shown run: the workflow's, those of the node
	    at engine path `node` (for a group instance, its nodes'), or with `all`, every workflow's. */
	async clearCache(node?: string, all = false): Promise<number> {
		const q = all ? '' : new URLSearchParams({ workflow: this.workflowId(), ...(node ? { node } : {}) });
		const cleared = await forgetResults(q);
		if (cleared === null) return 0;
		for (const [path, s] of Object.entries(this.nodes)) {
			if (all || !node || path === node || path.startsWith(`${node}/`)) {
				if (s.cached || s.stored) this.nodes[path] = { ...s, cached: false, stored: false };
			}
		}
		return cleared;
	}

	/** Stop the shown run, or take it off the queue if it hasn't started; with `all`, the runs
	    queued with it too (Cancel All). */
	async cancel(all = false): Promise<void> {
		if (this.id && (this.running || this.status === 'queued')) {
			await cancelQueued(this.id, all);
		}
	}

	/** Stop following every run (the workflow was closed). The runs carry on in the engine. */
	dispose(): void {
		for (const id of [...this.sockets.keys()]) this.close(id);
	}
}

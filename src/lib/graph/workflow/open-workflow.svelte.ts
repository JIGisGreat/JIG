/* One open workflow (`../workflow.svelte.ts`): its graph (`GraphDoc`), run state, unsaved changes and
   undo steps, which it pushes itself once an edit settles
   (docs/editors/window/saving-and-undo.md#undo), and saving. */

import { untrack } from 'svelte';
import { engine, report } from '#lib/app/engine.svelte.ts';
import { message, type EngineMessage } from '#lib/app/errors.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { GraphDoc } from '../editor.svelte.ts';
import { registry } from '../registry.svelte.ts';
import { RunState, type MovedSeed } from '../run.svelte.ts';
import type { DocGroup, WorkflowDoc } from '../types.ts';
import { changeKey, reachable, reentry, stepName } from './steps.ts';
import { runKey, sameRun, type RunShape } from './run-shape.ts';
import { saveWorkflow } from './saving.ts';
import { holding, onOperator } from './hands.ts';
import { api } from './requests.ts';
import { fileIn, keepPlace, placedKey, type Place } from './place.ts';

export { holdSteps } from './hands.ts';
export { api, getWorkflow } from './requests.ts';

export const ROOT_GROUP = 'root';

/** How long the document must stay unchanged before it's compared: Svelte Flow replaces a
    group's node list once per node as it measures them, so opening 500 nodes is 500 changes. */
const SETTLE_MS = 100;

/** How often a drag's change is looked at for live runs, at most
 * (docs/graph/execution/caching-and-live-runs.md#live-while-dragging). */
const DRAG_MS = 50;

export class Workflow {
	id = $state('');
	name = $state(newName('Untitled'));
	/** Serialized document as last saved, loaded or created; `dirty` compares against it. */
	baseline = $state('');
	/** Whether this workflow exists in the engine's store yet. */
	persisted = $state(false);
	/** What the saved workflow was when this read or saved it, which a save sends back so a
	    change made elsewhere since isn't replaced unseen (`./saving.ts`). Null: not saved yet. */
	revision: string | null = null;
	busy = $state(false);

	doc = new GraphDoc();
	run: RunState;

	// ── Undo (docs/editors/window/saving-and-undo.md#undo) ──
	/** The document as of the last undo step: an edit is the difference from it. */
	private committed = '';
	private committedDoc: WorkflowDoc | null = null;
	private stepTimer: ReturnType<typeof setTimeout> | undefined;
	private stopTracking: () => void;
	private stopOperators: () => void;

	// ── Changes ──
	/** The document as compared for changes (`changeKey`) the last time edits settled, and the
	    document itself: made once per edit, for `dirty` and the undo history. */
	private key = $state('');
	private latest: WorkflowDoc | null = null;
	/** Counts settles, so what reads `dirty` reads it again after each. */
	private settled = $state(0);
	/** The document changed since `key` was made: state, so the engine is told it's unsaved as
	    an edit starts rather than once it settles (docs/ai/building-workflows.md#open-workflows). */
	private pending = $state(false);
	private settleTimer: ReturnType<typeof setTimeout> | undefined;
	/** What a live run sees of the document (`runKey`), made once edits settle and no button is
	    held, and while one is, every `DRAG_MS` while an area with Live watches (`watchLive`),
	    `liveDragging` set (docs/graph/execution/caching-and-live-runs.md#live-while-dragging). */
	liveKey = $state('');
	liveDragging = $state(false);
	private liveTimer: ReturnType<typeof setTimeout> | undefined;
	private dragTimer: ReturnType<typeof setTimeout> | undefined;
	private liveWatchers = 0;
	/** What the document was made of (`RunShape`) when `latest` was made, and when `liveKey` was:
	    a drag that changes neither makes no document
	    (docs/graph/execution/caching-and-live-runs.md#live-while-dragging). */
	private latestShape: RunShape | null = null;
	private liveShape: RunShape | null = null;

	constructor(id: string) {
		this.id = id;
		this.doc.workflowId = id;
		this.run = new RunState(
			() => this.id,
			() => this.toDocument(),
			(seeds) => this.writeSeeds(seeds)
		);
		// Edits become steps once they settle: a drag when the pointer is let go, typing after a
		// pause, an operator as the next starts.
		this.stopOperators = onOperator(() => {
			if (this.pending || this.key !== this.committed) this.commitStep(undefined, true);
		});
		this.stopTracking = $effect.root(() => {
			// A run begun before a reload is picked up again from the engine's queue.
			$effect(() => {
				void engine.queue;
				untrack(() => this.run.resume());
			});
			$effect(() => {
				void this.id;
				void this.name;
				this.doc.track();
				untrack(() => {
					this.pending = true;
					clearTimeout(this.settleTimer);
					this.settleTimer = setTimeout(() => this.settle(), SETTLE_MS);
					if (this.liveWatchers && holding()) this.dragLive();
				});
			});
			$effect(() => {
				const key = this.key;
				if (key === this.committed) {
					clearTimeout(this.stepTimer);
					return;
				}
				clearTimeout(this.stepTimer);
				this.stepTimer = setTimeout(() => this.commitStep(), 300);
			});
		});
	}

	/** Start the history from the document as it is now (opened, created, reloaded). */
	private resetSteps(): void {
		clearTimeout(this.stepTimer);
		this.settle();
		this.committedDoc = this.latest;
		this.committed = this.key;
	}

	/** Compare the document as it is now. */
	private settle(): void {
		clearTimeout(this.settleTimer);
		this.pending = false;
		this.latest = this.toDocument();
		this.latestShape = this.runShape();
		this.key = changeKey(this.latest);
		this.settled++;
		this.settleLive();
	}

	private settleLive(): void {
		clearTimeout(this.liveTimer);
		if (holding()) {
			this.liveTimer = setTimeout(() => this.settleLive(), 100);
			return;
		}
		const key = runKey(this.latest!);
		if (key !== this.liveKey) this.liveKey = key;
		this.liveShape = this.latestShape;
		this.liveDragging = false;
	}

	/** An area with Live on watches the document while it's dragged; call what's returned to stop. */
	watchLive(): () => void {
		this.liveWatchers++;
		return () => void this.liveWatchers--;
	}

	/** What runs, looked at while a button is held, once every `DRAG_MS` at most. */
	private dragLive(): void {
		if (this.dragTimer) return;
		this.dragTimer = setTimeout(() => {
			this.dragTimer = undefined;
			if (!holding()) return;
			// A move changes no node's data: nothing to make.
			const shape = this.runShape();
			if (sameRun(this.liveShape, shape)) return;
			this.liveShape = shape;
			const key = runKey(this.toDocument());
			if (key === this.liveKey) return;
			this.liveKey = key;
			this.liveDragging = true;
		}, DRAG_MS);
	}

	/** What the document is made of, by reference, for `sameRun`. */
	private runShape(): RunShape {
		const doc = this.doc;
		const live: RunShape['live'] = new Map();
		for (const [id, g] of doc.live) live.set(id, { nodes: g.nodes, edges: g.edges, iface: JSON.stringify(g.iface) });
		const paths = [...doc.views].map((v) => v.path.map((p) => p.group).join('/')).join('|');
		return { groups: doc.groups, root: doc.rootId, paths, live };
	}

	/** Make the edits since the last step a step, named for what they did unless `name` is
	    given. `now` doesn't wait for a held button or move to end. */
	private commitStep(name?: string, now = false): void {
		clearTimeout(this.stepTimer);
		if (!now && holding()) {
			this.stepTimer = setTimeout(() => this.commitStep(), 100);
			return;
		}
		if (this.pending || !this.latest) this.settle();
		const before = this.committedDoc;
		const after = this.latest!;
		const key = this.key;
		const was = this.committed;
		if (!before || key === was) return;
		this.committed = key;
		this.committedDoc = after;
		const what = name === undefined ? stepName(before, after) : { name, deletes: false, fitted: false };
		// Frames fitted round their nodes as they're measured: no step, and opening leaves the
		// workflow saved.
		if (what.fitted) {
			if (this.baseline === was) this.baseline = key;
			return;
		}
		const enter = reentry(this.doc, before);
		history.push({
			name: what.name,
			deletes: what.deletes,
			workflow: this.id,
			where: () => this.name,
			undo: () => this.restore(before, after),
			redo: () => {
				this.restore(after, before);
				enter();
			}
		});
	}

	/** Seed nodes show the seed their last run used (docs/nodes/math.md#seed): write the seeds
	    the engine moved, as a step of their own, Move Seeds, apart from the edits before the
	    run. During a drag they join its step instead. */
	private writeSeeds(seeds: MovedSeed[]): void {
		const own = !holding();
		if (own) this.commitStep(undefined, true);
		// One pass over each group's nodes, however many seeds it has.
		const byGroup = new Map<string, Map<string, MovedSeed>>();
		for (const moved of seeds) {
			if (!byGroup.has(moved.group)) byGroup.set(moved.group, new Map());
			byGroup.get(moved.group)!.set(moved.node, moved);
		}
		for (const [group, moved] of byGroup) {
			if (!this.doc.groups[group]) continue;
			this.doc.liveGroup(group);
			const editor = this.doc.editorFor(group);
			editor.nodes = editor.nodes.map((n) => {
				const m = moved.get(n.id);
				return m ? { ...n, data: { ...n.data, values: { ...n.data.values, [m.input]: m.value } } } : n;
			});
		}
		if (own) {
			this.settle();
			this.commitStep(t('Move Seeds'), true);
		}
	}

	/** Put the workflow back to a version from its history, `other` the step's other end: a
	    rename or filing taken from the library since stays unless the step made one. */
	private restore(put: WorkflowDoc, other: WorkflowDoc): void {
		if (this.doc.locked) throw new Error(rpt('“{name}” is locked', { name: this.name }));
		clearTimeout(this.stepTimer);
		const doc = keepPlace(put, other, this.name, this.doc);
		this.name = doc.name;
		this.doc.catalogue = doc.catalogue ?? null;
		this.doc.replace(structuredClone(doc.groups), doc.root);
		this.committedDoc = doc;
		this.committed = this.serialize();
		void this.resolveLinks();
	}

	/** Take a version of this workflow the engine has saved from it (Move to New Workflow) as
	    an undo step named `step`, the edits before it a step of their own. Undo brings back the
	    version before, unsaved. */
	takeSaved(doc: WorkflowDoc, step: string): void {
		this.commitStep(undefined, true);
		this.name = doc.name;
		this.doc.catalogue = doc.catalogue ?? null;
		this.doc.locked = !!doc.locked;
		this.doc.replace(structuredClone(doc.groups), doc.root);
		this.settle();
		this.commitStep(step, true);
		this.revision = doc.revision ?? this.revision;
		this.baseline = this.key;
		this.persisted = true;
		void this.resolveLinks();
	}

	/** A rename or filing the engine saved (`./place.ts`), taken in and into what it was saved as,
	    neither unsaved nor a step; edits stay unsaved. The revision moves on only from `was`. */
	takePlace(place: Place, was?: string, revision?: string): void {
		this.commitStep(undefined, true);
		const clean = !this.dirty;
		if (place.name !== undefined) this.name = place.name;
		if (place.catalogue !== undefined) fileIn(this.doc, place.catalogue);
		this.settle();
		this.committed = this.key;
		this.committedDoc = this.latest;
		this.baseline = clean ? this.key : placedKey(this.baseline, place);
		if (revision && was === this.revision) this.revision = revision;
	}

	/** Closed: its steps go from the history. */
	dispose(): void {
		clearTimeout(this.stepTimer);
		clearTimeout(this.settleTimer);
		clearTimeout(this.liveTimer);
		clearTimeout(this.dragTimer);
		this.stopTracking();
		this.stopOperators();
		history.forget(this.id);
	}

	/** The graph differs from what was last saved, loaded or created. Drawn, it follows edits
	    once they settle; asked for right after one (Ctrl+S, closing), it compares the document
	    as it is. */
	get dirty(): boolean {
		void this.settled;
		const key = this.key;
		return (this.pending ? untrack(() => this.serialize()) : key) !== this.baseline;
	}

	toDocument(): WorkflowDoc {
		const doc = this.doc;
		const groups = doc.allGroups();
		groups[doc.rootId] = { ...groups[doc.rootId], name: this.name };
		// Groups an area is inside stay even if nothing uses them any more.
		const kept = reachable(groups, doc.rootId);
		for (const view of doc.views) {
			for (const p of view.path) if (groups[p.group] && !groups[p.group].link) kept[p.group] ??= groups[p.group];
		}
		return {
			format: 'jig.workflow',
			version: registry.workflowVersion,
			id: this.id,
			name: this.name,
			root: doc.rootId,
			groups: kept,
			...(doc.locked ? { locked: true } : {}),
			...(doc.catalogue ? { catalogue: doc.catalogue } : {})
		};
	}

	serialize(): string {
		return changeKey(this.toDocument());
	}

	load(doc: WorkflowDoc): void {
		this.id = doc.id;
		this.doc.workflowId = doc.id;
		this.name = doc.name;
		this.doc.reset(structuredClone(doc.groups), doc.root);
		this.doc.locked = !!doc.locked;
		this.doc.catalogue = doc.catalogue ?? null;
		this.revision = doc.revision ?? null;
		this.resetSteps();
		this.baseline = this.key;
		this.persisted = true;
		void this.resolveLinks();
	}

	/** Fill in linked definitions from their sources as saved
	    (docs/graph/groups.md#linked-workflows). Run after opening, adding a link, and saving a
	    workflow it may link from. */
	async resolveLinks(): Promise<void> {
		const keys = this.doc.linkKeys();
		if (!keys.length) return;
		try {
			const res = await api<{ groups: Record<string, DocGroup>; missing: Record<string, string>; missing_said?: Record<string, EngineMessage> }>('/api/links', {
				method: 'POST',
				body: JSON.stringify({ workflow: this.id, keys })
			});
			this.doc.applyLinks(res.groups, res.missing, res.missing_said);
		} catch (e) {
			report('warning', rpt('Couldn\'t load the linked groups of “{name}”: {error}', { name: this.name, error: message(e) }));
		}
	}

	/** A fresh graph with Group Input and Group Output, like a new Blender node tree. */
	init(): void {
		this.doc.reset(
			{ [ROOT_GROUP]: { name: this.name, interface: { inputs: [], outputs: [] }, nodes: [], links: [] } },
			ROOT_GROUP
		);
		const ed = this.doc.editorFor(ROOT_GROUP);
		const input = ed.findKind('group_input');
		const output = ed.findKind('group_output');
		if (input) ed.addNode(input, { x: -300, y: 0 });
		if (output) ed.addNode(output, { x: 150, y: 0 });
		ed.nodes = ed.nodes.map((n) => ({ ...n, selected: false }));
		this.resetSteps();
		this.baseline = this.key;
		this.persisted = false;
	}

	/** Write it. `quiet` (autosave) says nothing when it's saved (`./saving.ts`). */
	save(quiet = false): Promise<boolean> {
		if (this.doc.locked) {
			report('info', rpt('“{name}” is locked. Unlock it to change it.', { name: this.name }), {}, 2500);
			return Promise.resolve(false);
		}
		return saveWorkflow(this, quiet);
	}
}

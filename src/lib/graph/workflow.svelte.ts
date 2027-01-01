/* Open workflows. Each has its own graph (`GraphDoc`), run state and unsaved changes, so node
   editor areas can show different workflows at once (docs/editors/window/README.md). Areas showing
   the same workflow share one `Workflow`: the same graph, selection and runs, each area with its
   own `GraphEditor` (its path into groups) and view.

   A workflow stays open until it's closed, even when no area shows it, so switching an
   area to another workflow and back loses nothing (Blender keeps data blocks in memory
   the same way).

   One open workflow is a `Workflow` (`workflow/open-workflow.svelte.ts`); this module keeps the
   open ones, opens, locks and closes them, and follows changes made elsewhere. */

import { uuid } from '#lib/utils/uuid.ts';
import { unowned } from '#lib/utils/unowned.svelte.ts';
import { coalesced } from '#lib/utils/coalesced.ts';
import { mine, onDataChange, report, sayToEngine, type Cause, type DataChange } from '#lib/app/engine.svelte.ts';
import { refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import type { WorkflowDoc, WorkflowSummary } from './types.ts';
import { api, getWorkflow, Workflow } from './workflow/open-workflow.svelte.ts';

export { api, getWorkflow, holdSteps, ROOT_GROUP, Workflow } from './workflow/open-workflow.svelte.ts';

// ── Locking (docs/graph/model.md#locked-workflows) ───────────────────────────

/** Lock a workflow, saving it first if it has unsaved changes or was never saved. */
export async function lockWorkflow(wf: Workflow): Promise<void> {
	if ((wf.dirty || !wf.persisted) && !(await wf.save())) return;
	try {
		wf.revision = (await api<{ revision: string }>(`/api/workflows/${encodeURIComponent(wf.id)}/lock`, { method: 'POST' })).revision;
		wf.doc.locked = true;
		wf.baseline = wf.serialize();
		// The engine logs it.
	} catch (e) {
		report('error', rpt('Couldn\'t lock “{name}”: {error}', { name: wf.name, error: message(e) }));
	}
}

/** The workflow Unlock is asking about (`UnlockDialog.svelte`, mounted once in the window). */
export const unlocking = $state<{ id: string | null; name: string }>({ id: null, name: '' });

/** Ask the user to unlock a workflow. Only the user can: there's no node for it. */
export function askUnlock(id: string, name: string): void {
	unlocking.id = id;
	unlocking.name = name;
}

/** The workflow Delete is asking about (`DeleteWorkflowDialog.svelte`, mounted once in the
    window; `deleteWorkflow` in show-workflow.ts does it). */
export const deleting = $state<{ id: string | null; name: string }>({ id: null, name: '' });

/** Ask the user to delete a workflow: the dialog lists what uses it. */
export function askDeleteWorkflow(id: string, name: string): void {
	deleting.id = id;
	deleting.name = name;
}

/** Unlock, once the user has confirmed. */
export async function unlockWorkflow(id: string, name: string): Promise<void> {
	try {
		const { revision } = await api<{ revision: string }>(`/api/workflows/${encodeURIComponent(id)}/unlock`, { method: 'POST', body: JSON.stringify({ confirm: true }) });
		const wf = findOpen(id);
		if (wf) {
			wf.revision = revision;
			wf.doc.locked = false;
			wf.baseline = wf.serialize();
		}
	} catch (e) {
		report('error', rpt('Couldn\'t unlock “{name}”: {error}', { name, error: message(e) }));
	}
}

// ── Open workflows ───────────────────────────────────────────────────────────

export const workflows = $state<{
	open: Workflow[];
	/** Workflows in the engine's store, newest first. */
	saved: WorkflowSummary[];
}>({ open: [], saved: [] });

/** Read the saved list again; asked many times at once (a large import's announcements), it's
    read once, and once more after (`coalesced`). */
export const refreshSaved = coalesced(async () => {
	try {
		workflows.saved = await api('/api/workflows');
	} catch {
		/* the engine is away: keep the last list */
	}
});

export function findOpen(id: string | null | undefined): Workflow | undefined {
	return id ? workflows.open.find((w) => w.id === id) : undefined;
}

/** A new, unsaved workflow. Needs the node registry. */
export function newWorkflow(): Workflow {
	const wf = unowned(() => new Workflow(uuid()));
	wf.init();
	workflows.open = [...workflows.open, wf];
	return wf;
}

/** A new behaviour (docs/ai/agents/behaviours.md), as an asset so agents can use it: a
    copy of the behaviour new agents start on (an Agent Input feeding an Agent node, feeding
    the Agent Output), or, if that's gone, a workflow set to usage Behaviour. */
export async function newBehaviour(): Promise<Workflow> {
	const name = newName('Behaviour');
	let doc: WorkflowDoc | null = null;
	try {
		const key = (await api<{ default_behaviour: string }>('/api/agents')).default_behaviour;
		const [, source] = key.split(':');
		doc = source ? await api<WorkflowDoc>(`/api/workflows/${encodeURIComponent(source)}`) : null;
	} catch {
		doc = null;
	}
	// Made once the document is here: a Workflow without one can't be shown.
	const wf = unowned(() => new Workflow(uuid()));
	const root = doc?.groups[doc.root];
	if (doc && root?.usage === 'behaviour') {
		wf.load({
			...doc,
			id: wf.id,
			name,
			locked: false,
			groups: { ...doc.groups, [doc.root]: { ...root, name, asset: { catalogue: root.asset?.catalogue ?? null } } }
		});
		wf.persisted = false;
		wf.revision = null;
	} else {
		wf.init();
		wf.name = name;
		const ed = wf.doc.editorFor(wf.doc.rootId);
		ed.setUsage('behaviour');
		ed.setAsset(wf.doc.rootId, {});
	}
	workflows.open = [...workflows.open, wf];
	return wf;
}

const opening = new Map<string, Promise<Workflow | null>>();

/** The open workflow with this id, opening it from the store if it isn't open yet.
    Null if it can't be opened; `quiet` skips the error report (restoring a layout whose
    workflow was never saved, say). */
export function openWorkflow(id: string, quiet = false): Promise<Workflow | null> {
	const open = findOpen(id);
	if (open) return Promise.resolve(open);
	let pending = opening.get(id);
	if (!pending) {
		pending = (async () => {
			try {
				const doc = await getWorkflow(id);
				const wf = findOpen(id) ?? unowned(() => new Workflow(id));
				if (!findOpen(id)) {
					wf.load(doc);
					workflows.open = [...workflows.open, wf];
				}
				return wf;
			} catch (e) {
				if (!quiet) report('error', rpt('Couldn\'t open the workflow: {error}', { error: message(e) }));
				return null;
			} finally {
				opening.delete(id);
			}
		})();
		opening.set(id, pending);
	}
	return pending;
}

/** Close a workflow (the caller asks about unsaved changes first). */
export function closeWorkflow(wf: Workflow): void {
	wf.run.dispose();
	wf.dispose();
	workflows.open = workflows.open.filter((w) => w !== wf);
}

export const anyDirty = () => workflows.open.some((w) => w.dirty);

let picking: Promise<Workflow> | null = null;

/** What a node editor shows when it hasn't been given a workflow: one already open, else
    the most recently saved, else a new one. Areas asking at the same time get the same. */
export function defaultWorkflow(): Promise<Workflow> {
	if (workflows.open.length) return Promise.resolve(workflows.open[0]);
	picking ??= (async () => {
		try {
			await refreshSaved();
			const recent = workflows.saved[0];
			return (recent && (await openWorkflow(recent.id, true))) || newWorkflow();
		} finally {
			picking = null;
		}
	})();
	return picking;
}

/** A workflow's name, if it's open or saved: for saying where a link comes from. */
export function workflowName(id: string): string | undefined {
	return findOpen(id)?.name ?? workflows.saved.find((w) => w.id === id)?.name;
}

// ── Changes made elsewhere (docs/architecture/operations/how-it-works.md#keeping-views-current) ──

/** Follow saves and deletions, whoever made them: this tab, another tab, or a workflow. */
async function followChange(change: DataChange): Promise<void> {
	if (change.what !== 'workflow' && change.what !== '*') return;
	void refreshSaved();
	void refreshLibrary();
	// Linked instances follow their source's saved version (docs/graph/groups.md#linked-workflows).
	for (const w of workflows.open) if (w.id !== change.id) linksDue.add(w);
	if (linksDue.size) void resolveDue();
	const wf = change.what === 'workflow' ? findOpen(change.id) : undefined;
	// Renamed or filed in the library, from the version this read: taken in, edits kept unsaved.
	const from = wf?.revision;
	if (wf && change.place && (mine(change) || from === change.was || from === change.revision)) return wf.takePlace(change.place, change.was, change.revision);
	if (!wf || mine(change)) return;
	// Another tab or an API call is still the user; a workflow is named.
	const run = change.by?.kind === 'run' ? change.by.text : undefined;
	const name = wf.name;
	if (change.action === 'deleted') {
		wf.persisted = false;
		report('warning', run
			? rpt('The saved “{name}” was deleted by {run}. It\'s still open here; save it to keep it.', { name, run })
			: rpt('The saved “{name}” was deleted elsewhere. It\'s still open here; save it to keep it.', { name }));
		return;
	}
	if (wf.busy) return;
	const unsaved = () => report('warning', run
		? rpt('“{name}” was changed by {run} while you have unsaved changes. Ctrl+S asks whether to overwrite that version or reload it; Auto Save leaves it.', { name, run })
		: rpt('“{name}” was changed elsewhere while you have unsaved changes. Ctrl+S asks whether to overwrite that version or reload it; Auto Save leaves it.', { name }));
	if (wf.dirty) {
		unsaved();
		return;
	}
	try {
		const doc = await getWorkflow(wf.id);
		// Edited while it was fetched: what's there now is never replaced.
		if (wf.dirty) {
			unsaved();
			return;
		}
		if (run && change.by && change.action === 'saved') {
			// One undo step, named for who saved, so what was there before comes back.
			wf.takeSaved(doc, t('Save by “{who}”', { who: saver(change.by) }));
			report('info', rpt('“{name}” was changed by {run}. Undo brings back the version before.', { name, run }));
			return;
		}
		wf.load(doc);
		report('info', run ? rpt('Reloaded “{name}”: it was changed by {run}.', { name, run }) : rpt('Reloaded “{name}”: it was changed elsewhere.', { name }));
	} catch (e) {
		const error = message(e);
		report('warning', run
			? rpt('“{name}” was changed by {run}, and couldn\'t be reloaded: {error}', { name, run, error })
			: rpt('“{name}” was changed elsewhere, and couldn\'t be reloaded: {error}', { name, error }));
	}
}

/** The open workflows whose links are read again, once for a burst of saves. */
const linksDue = new Set<Workflow>();
const resolveDue = coalesced(async () => {
	const due = [...linksDue];
	linksDue.clear();
	await Promise.all(due.map((w) => w.resolveLinks()));
});

/** Who a run's save is named for: a chat's agent, else the workflow that ran. */
function saver(by: Cause): string {
	const agent = by.source?.kind === 'chat' ? by.source.agent?.name : undefined;
	return agent ?? by.workflow?.name ?? by.text;
}

onDataChange((c) => void followChange(c));

// The engine refuses a run's save over a workflow open here with unsaved changes
// (docs/ai/building-workflows.md#open-workflows), so it's told which are, as they change.
let saidUnsaved = '';
$effect.root(() => {
	$effect(() => {
		const ids = workflows.open.filter((w) => w.persisted && w.dirty).map((w) => w.id).sort();
		const text = ids.join('\n');
		if (text === saidUnsaved) return;
		saidUnsaved = text;
		sayToEngine('unsaved', { workflows: ids });
	});
});

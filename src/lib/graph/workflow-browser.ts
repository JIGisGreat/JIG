/* The Node Editor's browser of workflows (docs/editors/node-editor/header-and-sidebar.md#header), a
   data-block selector's mega menu (`BrowserMenu`): New Workflow and New Behaviour, but on a wall
   display; Recent, the open ones then the last saved; All by name; Workflows and Behaviours; and
   Assets, the workflows and groups marked as assets, a group's showing its workflow. Each shows its
   kind's icon, the same as in the Resource Manager. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { RECENT, savedAt } from '#lib/app/browser-entries.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { cataloguePath, libraryAssets } from '#lib/editors/assets/library.svelte.ts';
import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { workflowIcon } from './icons.ts';
import { newBehaviour, newWorkflow, openWorkflow, workflows, type Workflow } from './workflow.svelte.ts';

/** `show` shows a workflow in the area; `context` is a workflow's right-click. */
export function workflowBrowser(current: Workflow | undefined, show: (id: string) => void, context: (id: string) => MenuButtonItem[]): BrowserMenu {
	// One collator for the sort: making one per comparison is slow with hundreds.
	const order = new Intl.Collator(locale(), { numeric: true });
	const summaries = new Map(workflows.saved.map((s) => [s.id, s]));
	const open = new Set(workflows.open.map((w) => w.id));
	const kindOf = (usage?: string) => (usage === 'behaviour' ? 'behaviour' : 'workflow');

	const opened: BrowserEntry[] = workflows.open.map((w) => {
		const usage = w.doc.groups[w.doc.rootId]?.usage;
		const s = summaries.get(w.id);
		return {
			id: w.id,
			label: `${w.name}${w.dirty ? ' •' : ''}`,
			icon: workflowIcon({ usage, locked: w.doc.locked }),
			hint: w.persisted ? t('open', null, 'state') : t('unsaved'),
			description: s?.description,
			checked: w === current,
			kind: kindOf(usage),
			catalogue: cataloguePath(s?.catalogue),
			saved: savedAt(s?.updated),
			onclick: () => show(w.id),
			context: () => context(w.id)
		};
	});
	const shut: BrowserEntry[] = workflows.saved.filter((s) => !open.has(s.id)).map((s) => ({
		id: s.id,
		label: s.name,
		icon: workflowIcon(s),
		hint: s.default === 'changed' ? t('changed default') : undefined,
		description: s.description,
		checked: s.id === current?.id,
		kind: kindOf(s.usage),
		catalogue: cataloguePath(s.catalogue),
		saved: savedAt(s.updated),
		onclick: () => void openWorkflow(s.id).then((w) => w && show(w.id)),
		context: () => context(s.id)
	}));
	const all = [...opened, ...shut].sort((a, b) => order.compare(a.label, b.label));
	const byId = new Map(all.map((e) => [e.id, e]));

	// A workflow that's an asset is listed as itself; a group as an asset of its workflow.
	const assets: BrowserEntry[] = libraryAssets()
		.filter((a) => a.type === 'workflow')
		.flatMap((a): BrowserEntry[] => {
			const whole = byId.get(a.workflow.id);
			if (a.root) return whole ? [whole] : [];
			return [{
				id: a.key,
				label: a.name,
				icon: 'lucide:boxes',
				hint: a.workflow.name,
				description: a.description || tip('A group in {workflow}: opens its workflow', { workflow: a.workflow.name }),
				kind: kindOf(a.usage),
				catalogue: cataloguePath(a.catalogue),
				saved: savedAt(a.updated),
				onclick: () => (open.has(a.workflow.id) ? show(a.workflow.id) : void openWorkflow(a.workflow.id).then((w) => w && show(w.id))),
				context: whole?.context
			}];
		});

	return {
		// A wall display's node editor is view-only: nothing is made there.
		create: onWall() ? [] : [
			{ id: 'new', label: t('New Workflow'), icon: 'lucide:workflow', description: tip('An empty workflow'), onclick: () => show(newWorkflow().id) },
			{ id: 'new-behaviour', label: t('New Behaviour'), icon: 'lucide:bot-message-square', description: tip('A workflow an agent answers with: its Agent Output gives the reply'), onclick: () => void newBehaviour().then((wf) => show(wf.id)) }
		],
		recent: [...opened, ...shut.slice(0, Math.max(0, RECENT - opened.length))],
		all,
		kinds: [
			{ id: 'workflow', label: t('Workflows'), name: t('Workflow'), icon: 'lucide:workflow' },
			{ id: 'behaviour', label: t('Behaviours'), name: t('Behaviour'), icon: 'lucide:bot-message-square' }
		],
		assets
	};
}

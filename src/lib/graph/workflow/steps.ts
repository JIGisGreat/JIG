/* What a workflow saves (the groups its root reaches, linked ones as link entries), what's compared
   for unsaved changes, and what each undo step is called
   (docs/editors/window/saving-and-undo.md#undo). */

import type { GraphDoc } from '../editor.svelte.ts';
import type { DocGroup, DocNode, WorkflowDoc } from '../types.ts';
import type { Stroke } from '#lib/app/annotate/strokes.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** What a linked definition is saved as: where it comes from, plus the name and interface last
    seen, so its instances keep their sockets if the source goes
    (docs/graph/groups.md#linked-workflows). */
function linkEntry(g: DocGroup): DocGroup {
	return { name: g.name, interface: g.interface, nodes: [], links: [], link: g.link, ...(g.icon ? { icon: g.icon } : {}), ...(g.icon_colour ? { icon_colour: g.icon_colour } : {}) };
}

/** Groups reachable from the root through instances. Unused definitions are dropped on
    save, like Blender's zero-user data blocks. Linked definitions are saved as link
    entries; what's inside them isn't this workflow's. Iterative, so nesting depth is
    unlimited. */
export function reachable(groups: Record<string, DocGroup>, root: string): Record<string, DocGroup> {
	const keep: Record<string, DocGroup> = {};
	const stack = [root];
	while (stack.length) {
		const id = stack.pop()!;
		if (keep[id] || !groups[id]) continue;
		if (groups[id].link) {
			keep[id] = linkEntry(groups[id]);
			continue;
		}
		keep[id] = groups[id];
		for (const n of groups[id].nodes) if (n.group) stack.push(n.group);
	}
	return keep;
}

/** The document as compared for unsaved changes: a link entry's name and interface are a
    cache of its source, so a change there isn't a change here. */
export function changeKey(doc: WorkflowDoc): string {
	const groups = Object.fromEntries(
		Object.entries(doc.groups).map(([id, g]) => [id, g.link ? { link: g.link } : g])
	);
	return JSON.stringify({ ...doc, groups });
}

/** Each step's name as it's shown, by its English, which the history compares. */
const SHOWN: Record<string, () => string> = {
	'Rename Workflow': () => t('Rename Workflow'),
	'Move to Catalogue': () => t('Move to Catalogue'),
	'Make Group': () => t('Make Group'),
	'Make Unique': () => t('Make Unique'),
	'Make Local': () => t('Make Local'),
	'Ungroup': () => t('Ungroup'),
	'Change Interface': () => t('Change Interface'),
	'Mark as Asset': () => t('Mark as Asset'),
	'Clear Asset': () => t('Clear Asset'),
	'Change Asset': () => t('Change Asset'),
	'Rename Group': () => t('Rename Group'),
	'Change Value': () => t('Change Value'),
	'Change Items': () => t('Change Items'),
	'Toggle Mute': () => t('Toggle Mute'),
	'Resize Node': () => t('Resize Node'),
	'Toggle Node Preview': () => t('Toggle Node Preview'),
	'Toggle Node Panel': () => t('Toggle Node Panel'),
	'Toggle Collapse': () => t('Toggle Collapse'),
	'Toggle Unused Sockets': () => t('Toggle Unused Sockets'),
	'Rename Node': () => t('Rename Node'),
	'Change Colour': () => t('Change Colour'),
	'Change Node': () => t('Change Node'),
	'Frame': () => t('Frame'),
	'Move': () => t('Move'),
	'Reorder Links': () => t('Reorder Links'),
	'Add Node': () => t('Add Node'),
	'Add Nodes': () => t('Add Nodes'),
	'Delete': () => t('Delete'),
	'Relink': () => t('Relink'),
	'Link': () => t('Link'),
	'Unlink': () => t('Unlink'),
	'Edit': () => t('Edit'),
	'Annotate': () => t('Annotate'),
	'Erase Annotation': () => t('Erase Annotation'),
	'Delete Annotations': () => t('Delete Annotations'),
};

/** What an edit did, for the undo history, translated, and whether it deleted something (for its
    sound, docs/editors/window/tray.md#sounds): compares two versions of a workflow. `fitted`: all
    it did was fit frames round their nodes, which isn't an edit (`fittedOnly`). */
export function stepName(a: WorkflowDoc, b: WorkflowDoc): { name: string; deletes: boolean; fitted: boolean } {
	const name = whatChanged(a, b);
	// A fit that changes only a height is a 'Change Node'.
	const fitted = (name === 'Change Node' || name === 'Resize Node' || name === 'Move') && fittedOnly(a, b);
	return { name: SHOWN[name]?.() ?? name, deletes: name === 'Delete' || name === 'Delete Annotations', fitted };
}

/** For a change `whatChanged` calls only a node's change, resize or move: whether every node it changed is a frame
    with nodes in it, its place and size and nothing else, as fitting it round them does when they're
    first measured (opening a workflow) or change size by themselves. The edit that made them change
    size is a step of its own. */
function fittedOnly(a: WorkflowDoc, b: WorkflowDoc): boolean {
	for (const [gid, gb] of Object.entries(b.groups)) {
		const before = new Map(a.groups[gid].nodes.map((n) => [n.id, n]));
		let holding: Set<string> | null = null;
		for (const x of gb.nodes) {
			const y = before.get(x.id)!;
			const moved = x.position[0] !== y.position[0] || x.position[1] !== y.position[1];
			if (!moved && (x.ui === y.ui || JSON.stringify(x.ui) === JSON.stringify(y.ui))) continue;
			holding ??= new Set(gb.nodes.flatMap((n) => (n.parent ? [n.parent] : [])));
			if (!holding.has(x.id)) return false;
			const { width: _w, height: _h, ...rest } = x.ui ?? {};
			const { width: _v, height: _g, ...was } = y.ui ?? {};
			if (JSON.stringify(rest) !== JSON.stringify(was)) return false;
		}
	}
	return true;
}

/** What a change to a node's `ui` was named, by what it changed: Ctrl+H, H, F2 and the colour are
    named as their menu items are. */
function uiChange(x: DocNode['ui'], y: DocNode['ui']): string {
	if (!!x?.collapsed !== !!y?.collapsed) return 'Toggle Collapse';
	if (!!x?.hide_unused !== !!y?.hide_unused) return 'Toggle Unused Sockets';
	if (x?.label !== y?.label) return 'Rename Node';
	if (x?.colour !== y?.colour) return 'Change Colour';
	return 'Change Node';
}

/** What a change to a group's annotations was: a stroke drawn (added at the end), all of them
    deleted, or some erased; '' for none. */
function annotation(a: Stroke[], b: Stroke[]): string {
	const was = JSON.stringify(a);
	if (was === JSON.stringify(b)) return '';
	if (!b.length) return 'Delete Annotations';
	return b.length === a.length + 1 && JSON.stringify(b.slice(0, -1)) === was ? 'Annotate' : 'Erase Annotation';
}

/** What added a group: Make Local or Make Unique when an instance that was there already now
    names another definition (a link's, or a shared one's copy), else Make Group. */
function madeGroup(a: WorkflowDoc, b: WorkflowDoc): string {
	for (const [gid, gb] of Object.entries(b.groups)) {
		const before = new Map((a.groups[gid]?.nodes ?? []).map((n) => [n.id, n.group]));
		for (const n of gb.nodes) {
			const was = before.get(n.id);
			if (was && n.group && was !== n.group) return /^(lib:|prompt:|lib@|prompt@)/.test(was) ? 'Make Local' : 'Make Unique';
		}
	}
	return 'Make Group';
}

function whatChanged(a: WorkflowDoc, b: WorkflowDoc): string {
	if (a.name !== b.name) return 'Rename Workflow';
	if ((a.catalogue ?? null) !== (b.catalogue ?? null)) return 'Move to Catalogue';
	const ids = (d: WorkflowDoc) => Object.keys(d.groups).sort().join('|');
	if (ids(a) !== ids(b)) return Object.keys(b.groups).length > Object.keys(a.groups).length ? madeGroup(a, b) : 'Ungroup';
	let added = 0;
	let removed = 0;
	let linked = 0;
	let unlinked = 0;
	const changed = new Set<string>();
	let annotated = '';
	for (const [gid, gb] of Object.entries(b.groups)) {
		const ga = a.groups[gid];
		annotated ||= annotation(ga.annotations ?? [], gb.annotations ?? []);
		if (JSON.stringify(ga.interface) !== JSON.stringify(gb.interface)) changed.add('Change Interface');
		if (JSON.stringify(ga.asset ?? null) !== JSON.stringify(gb.asset ?? null)) changed.add(gb.asset && !ga.asset ? 'Mark as Asset' : !gb.asset ? 'Clear Asset' : 'Change Asset');
		if (ga.name !== gb.name) changed.add('Rename Group');
		const na = new Map(ga.nodes.map((n) => [n.id, n]));
		const nb = new Map(gb.nodes.map((n) => [n.id, n]));
		for (const id of nb.keys()) if (!na.has(id)) added++;
		for (const id of na.keys()) if (!nb.has(id)) removed++;
		for (const [id, x] of nb) {
			const y = na.get(id);
			if (!y) continue;
			if (JSON.stringify(x.values) !== JSON.stringify(y.values) || JSON.stringify(x.properties) !== JSON.stringify(y.properties)) changed.add('Change Value');
			if (JSON.stringify(x.items ?? {}) !== JSON.stringify(y.items ?? {})) changed.add('Change Items');
			if (!!x.mute !== !!y.mute) changed.add('Toggle Mute');
			if (x.ui?.width !== y.ui?.width) changed.add('Resize Node');
			else if (x.ui?.preview !== y.ui?.preview) changed.add('Toggle Node Preview');
			else if (JSON.stringify(x.ui?.panels) !== JSON.stringify(y.ui?.panels)) changed.add('Toggle Node Panel');
			else if (JSON.stringify(x.ui) !== JSON.stringify(y.ui)) changed.add(uiChange(x.ui, y.ui));
			if (x.parent !== y.parent) changed.add('Frame');
			if (x.position[0] !== y.position[0] || x.position[1] !== y.position[1]) changed.add('Move');
		}
		const la = new Map(ga.links.map((l) => [l.id, l]));
		const lb = new Map(gb.links.map((l) => [l.id, l]));
		for (const id of lb.keys()) if (!la.has(id)) linked++;
		for (const id of la.keys()) if (!lb.has(id)) unlinked++;
		for (const [id, l] of lb) if (la.has(id) && la.get(id)!.order !== l.order) changed.add('Reorder Links');
	}
	if (added) return added === 1 ? 'Add Node' : 'Add Nodes';
	if (removed) return 'Delete';
	if (linked && unlinked) return 'Relink';
	if (linked) return 'Link';
	if (unlinked) return 'Unlink';
	if (annotated) return annotated;
	const order = ['Change Value', 'Change Items', 'Change Interface', 'Mark as Asset', 'Clear Asset', 'Change Asset', 'Rename Group', 'Toggle Mute', 'Frame', 'Reorder Links', 'Toggle Node Preview', 'Toggle Node Panel', 'Toggle Collapse', 'Toggle Unused Sockets', 'Rename Node', 'Change Colour', 'Change Node', 'Resize Node', 'Move'];
	return order.find((n) => changed.has(n)) ?? 'Edit';
}

/** For redo (undoing leaves a group the step made, as the group goes): each area that's in one,
    as when Ctrl+G entered it, is taken back in, if it's still where undo left it
    (docs/editors/window/saving-and-undo.md#undo). Call as the step is made; returns what redo
    calls once the groups are back. */
export function reentry(doc: GraphDoc, before: WorkflowDoc): () => void {
	const made = [...doc.views].flatMap((view) => {
		const path = view.path;
		const at = path.findIndex((p, i) => i > 0 && !before.groups[path[i - 1].group]?.nodes.some((n) => n.id === p.instance));
		return at > 0 ? [{ view, path, at }] : [];
	});
	return () => {
		for (const { view, path, at } of made) {
			const here = view.path;
			if (doc.views.has(view) && here.length === at && here.every((p, i) => p.instance === path[i].instance)) view.path = doc.validPath(path);
		}
	};
}

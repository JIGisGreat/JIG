/* One Resource Manager's state (docs/editors/resource-manager.md): the kind and catalogue chosen,
   the filters, what's shown and how it's sorted, the selection, and opening and deleting.
   ResourceManager.svelte makes one per area; its menus and keys are in `resource-menus.ts`. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type ListView from '#lib/components/ListView.svelte';
import type { ListColumn } from '#lib/components/ListView.svelte';
import { keepWidths, sizedColumns, thumbnailSize } from '#lib/app/list-view.ts';
import { pick } from '#lib/app/select-many.ts';
import { gridMove, reveal } from '#lib/app/grid-keys.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { viewFor } from '#lib/app/interface.svelte.ts';
import { isHere, place, setCollection, shows, type ProjectItem } from '#lib/app/project.svelte.ts';
import { collectionsShown } from '#lib/app/collections.svelte.ts';
import { askDeleteWorkflow, refreshSaved } from '#lib/graph/workflow.svelte.ts';
import { loadDashboards } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { loadLayouts } from '#lib/editors/layout/layouts.svelte.ts';
import { loadAgents } from '#lib/editors/chat/agents.svelte.ts';
import { showChatInWorkspace } from '#lib/editors/chat/chats.svelte.ts';
import { matches } from '#lib/utils/search.ts';
import { dragLabel } from '#lib/utils/drag_image.ts';
import { ALL, ASSET_DRAG_TYPE, catalogueAndChildren, library, RESOURCES_DRAG_TYPE, refreshLibrary, UNASSIGNED } from './library.svelte.ts';
import { loadImages } from './images.svelte.ts';
import { keepShown, readOldFilter, type KindFilter } from './kind-filter.ts';
import { resourceActions } from './resource-menus.ts';
import { deleteLabel, KINDS, nodeDrag, resourceTip, usage, type Resource, type ResourceKind } from './resources.svelte.ts';
import { loadAssetLibraries } from './asset-libraries.svelte.ts';
import { openResource, setDragData } from './resource-open.ts';
import { resourcesIn } from './library-resources.ts';
import { loadLooks } from './look-resources.ts';
import { canFile, deleteResources, moveResources, removeResource } from './several.ts';
import { deleteUsed } from '../sites/site-uses.ts';

export type Sort = 'name' | 'type' | 'catalogue' | 'users' | 'modified';
const SORTS: Sort[] = ['name', 'type', 'catalogue', 'users', 'modified'];

/** The list's columns after the name, in order, with their widths. */
export type Column = 'type' | 'catalogue' | 'users' | 'modified';
export const COLUMNS: (ListColumn & { key: Column })[] = [
	{ key: 'type', get label() { return t('Type'); }, width: 'minmax(0, 8rem)' },
	{ key: 'catalogue', get label() { return t('Catalogue'); }, width: 'minmax(0, 10rem)' },
	{ key: 'users', get label() { return t('Users'); }, width: '3.5rem', align: 'right' },
	{ key: 'modified', get label() { return t('Modified'); }, width: '7.5rem', align: 'right' }
];

export const ASSET_FILTERS = [
	{ value: 'all', get label() { return t('All'); } },
	{ value: 'assets', get label() { return t('Assets'); } },
	{ value: 'others', get label() { return t('Unmarked'); } }
];

export interface ResourceSpace extends Record<string, unknown>, KindFilter {
	/** `all`, `unassigned` or a catalogue id, within `kind`. */
	catalogue:  string;
	/** The tree the selection is in: `all` or a kind. */
	kind?:    'all' | ResourceKind;
	query:    string;
	tree:     boolean;
	sidebar:  boolean;
	/** Catalogues expanded in the trees. */
	expanded: string[];
	/** Trees (`all` or a kind) whose catalogues are shown. */
	trees?:   string[];
	/** The keys selected. */
	selected: string[];
	/** The asset library shown: '' this install's, '*' all, or a library's id. */
	library?:  string;
	/** Assets, resources that aren't, or both. */
	assets?:  'all' | 'assets' | 'others';
	/** Only what nothing uses, as Blender's Orphan Data. */
	unused?:  boolean;
	/** In a project, what's outside it too (docs/library/projects.md#being-in-a-project). */
	all_projects?: boolean;
	/** The collection shown, its items in place of a catalogue's (docs/library/projects.md#collections). */
	collection?: string | null;
	/** The collections' tree is shown, and the rows open in it (their paths). */
	collections_open?: boolean;
	collections_expanded?: string[];
	/** The list's columns hidden; the name always shows. */
	columns_hidden?: Column[];
	/** The list's columns' widths, at Resolution Scale 1; the rest at their own. */
	column_widths?: Partial<Record<Column, number>>;
}

const kind_order = new Map(KINDS.map((k, i) => [k.kind, i]));

/** Read everything again. */
export const refreshResources = () => Promise.all([refreshLibrary(), refreshSaved(), loadAgents(), loadDashboards(), loadLayouts(), loadLooks(), loadImages(), loadAssetLibraries()]);

/** How many use it, once that's been read. */
export const users = (r: Resource) => usage.users[r.key]?.length ?? 0;

export function resourceSpace(area: AreaLeaf): ResourceSpace {
	const space = area_space<ResourceSpace>(area, 'assets', () => ({ catalogue: ALL, query: '', tree: true, sidebar: true, expanded: [], selected: [] }));
	// Here, so it's read however the area came: the layout, a saved workspace, a dashboard.
	readOldFilter(space, KINDS.map((k) => k.kind));
	return space;
}

const every_kind = KINDS.map((k) => k.kind);

/** Show a collection's items, and make it the window's active one where what's made can join it:
    in the window's project, or in none. */
function collectionIn(space: ResourceSpace, key: string | null): void {
	space.collection = key;
	if (key) Object.assign(space, { kind: 'all', catalogue: ALL });
	const c = key ? place.collections.find((x) => x.key === key) : undefined;
	setCollection(c && isHere(c) ? c.key : null);
}

/** Show a collection in a Resource Manager (the command palette's). */
export async function showCollection(key: string): Promise<void> {
	const area = await editorArea('assets');
	if (area) collectionIn(resourceSpace(area), key);
}

export class ResourceView {
	readonly #area: AreaLeaf;
	readonly #space: ResourceSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	/** The area's state for the Resource Manager, kept with the layout. */
	get space(): ResourceSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = resourceSpace(area);
		// Kept before several could be selected: one key or none.
		if (!Array.isArray(this.#space.selected)) this.#space.selected = this.#space.selected ? [this.#space.selected as string] : [];
		void refreshResources();
	}

	known = $derived(new Set(library.catalogues.map((c) => c.id)));
	kind = $derived<'all' | ResourceKind>(this.space.kind && this.space.kind !== 'all' && KINDS.some((k) => k.kind === this.space.kind) ? this.space.kind : 'all');
	trees = $derived(this.space.trees ?? ['all']);
	asset_filter = $derived(this.space.assets ?? 'all');
	unused = $derived(!!this.space.unused && usage.read);

	/** This install's resources, or an asset library's too (`space.library`). */
	items = $derived(resourcesIn(this.space.library));
	kinds_shown = $derived(new Set(this.space.kinds_shown ?? every_kind));
	/** The kind filter leaves some kind out. */
	narrowed = $derived(every_kind.some((k) => !this.kinds_shown.has(k)));
	/** What the filters let through, for the trees' counts. */
	filtered = $derived(this.items.filter((r) => (this.asset_filter === 'all' || (this.asset_filter === 'assets') === r.asset) && (!this.unused || !users(r)) && this.kinds_shown.has(r.kind) && shows(r.key, this.space.all_projects)));

	// Its view options (docs/editors/window/toolbar-and-sidebar.md#view-options).
	view = $derived(viewFor(this.area));
	/* Thumbnails' size, in pixels at Resolution Scale 1; at 32 or less each is a row, its icon
	   beside its name and its marks after it. */
	thumb = $derived(thumbnailSize(this.area));
	small = $derived(this.thumb <= 32);
	// Half the height of a large thumbnail (4:3).
	thumb_icon = $derived(`${this.small ? this.thumb / 16 : (this.thumb * 0.375) / 16}rem`);
	sort = $derived((SORTS as string[]).includes(this.view.sort as string) ? (this.view.sort as Sort) : 'name');

	#paths = $derived(new Map(library.catalogues.map((c) => [c.id, c.path])));
	cataloguePath = (r: Resource) => (r.catalogue && this.#paths.get(r.catalogue)) || '';

	/** The collection shown, while it's in the window's project (any outside one, and a project). */
	collection = $derived.by(() => {
		const key = this.space.collection;
		if (!key) return undefined;
		// Outside a project, a project listed as a folder is shown the same way.
		return collectionsShown().find((c) => c.key === key) ?? (place.project ? undefined : place.projects.find((p) => p.key === key));
	});
	/** Its files and folders, read by `CollectionFiles.svelte` when it's shown and changes. */
	files = $state<ProjectItem[]>([]);

	#holds = $derived.by(() => {
		const keys = new Set(this.collection?.keys ?? []);
		const workflows = new Set([...keys].filter((k) => k.startsWith('lib:')).map((k) => k.split(':')[1]));
		return (r: Resource) => keys.has(r.key) || (!!r.workflow && workflows.has(r.workflow.id));
	});

	shown = $derived.by(() => {
		const { space, known, kind, collection } = this;
		const holds = this.#holds;
		const inside = known.has(space.catalogue) ? catalogueAndChildren(space.catalogue) : null;
		const list = this.filtered.filter((r) => {
			if (collection) return holds(r) && matches(space.query, r.name, r.description, r.sub, r.author, ...r.tags);
			if (kind !== 'all' && r.kind !== kind) return false;
			if (space.catalogue === UNASSIGNED && r.catalogue && known.has(r.catalogue)) return false;
			if (inside && !(r.catalogue && inside.has(r.catalogue))) return false;
			return matches(space.query, r.name, r.description, r.sub, r.author, ...r.tags);
		});
		const dir = this.view.reverse ? -1 : 1;
		const name = (a: Resource, b: Resource) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' });
		const by: Record<Sort, (a: Resource, b: Resource) => number> = {
			name,
			type: (a, b) => (kind_order.get(a.kind) ?? 0) - (kind_order.get(b.kind) ?? 0) || a.sub.localeCompare(b.sub),
			catalogue: (a, b) => this.cataloguePath(a).localeCompare(this.cataloguePath(b)),
			users: (a, b) => users(a) - users(b),
			modified: (a, b) => a.updated.localeCompare(b.updated)
		};
		const sort = this.sort;
		// Ties by name, as Blender's File Browser keeps them.
		return [...list].sort((a, b) => dir * by[sort](a, b) || name(a, b));
	});

	// ── Filters ──────────────────────────────────────────────────────────────

	/** The kinds shown, named while there are two or fewer. */
	#kinds_label = $derived.by(() => {
		if (!this.narrowed) return '';
		const kinds = KINDS.filter((k) => this.kinds_shown.has(k.kind));
		if (!kinds.length) return t('No Kinds');
		return kinds.length <= 2 ? kinds.map((k) => k.label).join(', ') : t(['{n} Kind', '{n} Kinds'], { n: kinds.length });
	});

	filter_label = $derived(
		[this.#kinds_label, this.asset_filter !== 'all' && ASSET_FILTERS.find((f) => f.value === this.asset_filter)?.label, this.unused && t('Unused')].filter(Boolean).join(', ')
	);

	resetFilters(): void {
		this.space.assets = 'all';
		this.space.unused = false;
		delete this.space.kinds_shown;
	}

	showKind(k: ResourceKind, show: boolean): void {
		const others = [...this.kinds_shown].filter((x) => x !== k);
		keepShown(this.space, show ? [...others, k] : others, every_kind);
	}

	/** Every kind back on when any is off, else every kind off, to turn on only one or two. */
	toggleKinds(): void {
		keepShown(this.space, this.narrowed ? every_kind : [], every_kind);
	}

	// ── The list's columns ───────────────────────────────────────────────────

	hidden_columns = $derived(this.space.columns_hidden ?? []);
	columns = $derived(sizedColumns(COLUMNS.filter((c) => !this.hidden_columns.includes(c.key)), this.space.column_widths));
	list = $state<ListView<unknown>>();

	resize(set: Record<string, number>): void {
		this.space.column_widths = keepWidths(this.space.column_widths, set);
	}

	// ── Choosing and selecting ───────────────────────────────────────────────

	picked = $derived(new Set(this.space.selected));
	/** What's selected and shown, which is what its actions act on. */
	chosen = $derived(this.shown.filter((r) => this.picked.has(r.key)));
	/** The one selected, for the sidebar. */
	selected = $derived(this.chosen.length === 1 ? this.chosen[0] : undefined);
	#anchor: string | null = null;

	select(keys: string[]): void {
		this.space.selected = keys;
	}

	choose(tree: 'all' | ResourceKind, id: string): void {
		this.space.kind = tree;
		this.space.catalogue = id;
		this.space.collection = null;
	}

	/** Show a collection's items and make it the window's active collection, as clicking one in
	    Blender's Outliner does; null shows the project's catalogues again with none active. */
	showCollection(key: string | null): void {
		collectionIn(this.space, key);
	}

	toggleTree(tree: string): void {
		this.space.trees = this.trees.includes(tree) ? this.trees.filter((t) => t !== tree) : [...this.trees, tree];
	}

	move(keys: string[], catalogue: string | null): void {
		void moveResources(this.items.filter((r) => keys.includes(r.key) && canFile(r)), catalogue);
	}

	/** The catalogue shown, for new things to be filed in. */
	here(): string | null {
		return this.known.has(this.space.catalogue) ? this.space.catalogue : null;
	}

	/** Select what was just made, with the sidebar open to name it. */
	made(key: string): void {
		this.space.selected = [key];
		this.space.sidebar = true;
	}

	/** The Thumbnails' grid, whose columns the arrow keys move across; and the body, to find
	    a tile or a row in. */
	grid = $state<HTMLElement>();
	main = $state<HTMLElement>();

	/** An arrow key: select the next one along, or a row up or down (`gridMove`); false for a
	    key that doesn't move the selection. */
	step(key: string): boolean {
		const order = this.shown;
		const from = this.#anchor && this.picked.has(this.#anchor) ? this.#anchor : this.space.selected.at(-1);
		const grid = this.view.display === 'list' ? null : this.grid;
		const to = gridMove(key, order.findIndex((r) => r.key === from), order.length, grid);
		if (to === null) return false;
		this.select([(this.#anchor = order[to].key)]);
		reveal(this.main, order[to].key);
		return true;
	}

	#choose_one(e: MouseEvent | KeyboardEvent, r: Resource) {
		({ keys: this.space.selected, anchor: this.#anchor } = pick(e, r.key, this.shown.map((x) => x.key), { keys: this.space.selected, anchor: this.#anchor }));
	}

	/** What a tile and a list row share: choosing, opening, the right-click and dragging. */
	item(r: Resource) {
		return {
			role: 'option',
			'aria-selected': this.picked.has(r.key),
			'data-key': r.key,
			tabindex: 0,
			draggable: true,
			'data-tooltip': [r.name, r.description, (nodeDrag(r) ? `${tip('Drag onto a node editor to add it.')} ` : '') + resourceTip(r)].filter(Boolean).join('\n'),
			onclick: (e: MouseEvent) => {
				// Focused, which a press on a row's empty space (a box's start) doesn't do, so the
				// arrow keys aren't a field's that had focus.
				(e.currentTarget as HTMLElement).focus({ preventScroll: true });
				this.#choose_one(e, r);
			},
			ondblclick: () => void this.open(r),
			onkeydown: (e: KeyboardEvent) => {
				if (e.key === 'Enter') {
					e.preventDefault();
					void this.open(r);
				} else if (e.key === ' ') {
					e.preventDefault();
					this.#choose_one(e, r);
				}
			},
			oncontextmenu: (e: MouseEvent) => {
				e.preventDefault();
				if (!this.picked.has(r.key)) this.select([r.key]);
				openContextMenu(e.clientX, e.clientY, resourceActions(this), this.chosen.length > 1 ? `${this.chosen.length} Resources` : r.name);
			},
			ondragstart: (e: DragEvent) => {
				// One selected takes the selection with it onto a catalogue.
				if (!this.picked.has(r.key)) this.select([r.key]);
				setDragData(e, r, this.chosen);
				dragLabel(e, this.chosen.length > 1 ? t(['{n} resource', '{n} resources'], { n: this.chosen.length }) : r.name);
			}
		} as const;
	}

	// ── Opening and deleting ─────────────────────────────────────────────────

	/** Double-click: open a workflow in a node editor, anything else in its own editor. */
	open = (r: Resource): Promise<void> | void => openResource(r);

	async chat(r: Resource): Promise<void> {
		if (!r.agent) return;
		await showChatInWorkspace({ agent: r.agent.key });
	}

	confirm = $state<Resource | null>(null);
	/** Several to delete, asked about together. */
	confirm_many = $state<Resource[]>([]);

	async reallyDelete(): Promise<void> {
		const r = this.confirm;
		this.confirm = null;
		// What a site uses is asked about by name, and taken out of it in the same step.
		if (r && !(await deleteUsed([r.key], r.name, deleteLabel(r), (first) => removeResource(r, first).then(() => true)))) return;
		if (r) this.space.selected = this.space.selected.filter((k) => k !== r.key);
	}

	async reallyDeleteMany(): Promise<void> {
		const rs = this.confirm_many;
		this.confirm_many = [];
		await deleteResources(rs);
		this.space.selected = this.space.selected.filter((k) => !rs.some((r) => r.key === k));
	}

	/** Delete, asking first: one by its own dialog, several together. */
	askDeleteAll(rs: Resource[]): void {
		rs = rs.filter((r) => !r.library);
		if (rs.length === 1) this.askDelete(rs[0]);
		else if (rs.length) this.confirm_many = rs;
	}

	/** Delete, asking first: a workflow through its own dialog, which lists what links it. */
	askDelete(r: Resource): void {
		if (r.library) return;
		if (r.workflow) {
			if (r.workflow.root) askDeleteWorkflow(r.workflow.id, r.name);
		} else this.confirm = r;
	}
}

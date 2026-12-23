/* One Containers editor's state (docs/editors/containers/editor.md): the kind shown, its list
   asked for a page at a time, searched, narrowed, sorted and grouped by the engine, the item
   selected and its inspect for the sidebar, the rows in view, what asks first, and the changes
   Docker's events announce, each answered by asking again for only what changed.
   ContainersEditor.svelte makes one per area; its menus and keys are in `containers-menus.ts`. */

import { onDataChange, type DataChange } from '#lib/app/engine.svelte.ts';
import { viewFor } from '#lib/app/interface.svelte.ts';
import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { pullImage, type Question } from './container-actions.ts';
import { containers, inspect, keyOf, listPage, loadStatus, type Container, type Inspected, type Item, type Kind } from './containers.svelte.ts';

export interface ContainersSpace extends Record<string, unknown> {
	kind: Kind;
	query: string;
	/** Each kind's filter: a container's state, whether the rest are used. */
	shows: Partial<Record<Kind, string>>;
	sorts: Partial<Record<Kind, { by: string; desc: boolean }>>;
	/** Each kind's selected item, by its id (a volume's name). */
	selected: Partial<Record<Kind, string>>;
	/** The stacks folded, by Compose project. */
	folded: string[];
	/** Add Container's form shows in the sidebar. */
	adding: boolean;
	/** The sidebar's tab: the item, or a container's Run tab. */
	tab?: 'item' | 'run';
	/** The kinds' list (T) shows. */
	toolbar: boolean;
	sidebar: boolean;
}

export const containersSpace = (area: AreaLeaf) =>
	area_space<ContainersSpace>(area, 'containers', () => ({ kind: 'containers', query: '', shows: {}, sorts: {}, selected: {}, folded: [], adding: false, toolbar: true, sidebar: true }));

/** Show a kind in a Containers editor, one of it selected. */
export async function showContainers(kind: Kind = 'containers', key?: string): Promise<void> {
	const area = await editorArea('containers');
	if (!area) return;
	const s = containersSpace(area);
	Object.assign(s, { kind, query: '', adding: false });
	if (key) s.selected = { ...s.selected, [kind]: key };
}

/** How many are asked for at a time, and at most at once. */
export const PAGE = 100;
const MOST = 500;
// How long changes announced together wait before the list is asked for again, in ms.
const SETTLE = 150;

/** One kind's rows asked for so far, of `total`. */
class Listing {
	rows = $state.raw<Item[]>([]);
	total = $state(0);
	counts = $state.raw<Record<string, number>>({});
	stacks = $state.raw<Record<string, { containers: number; running: number }>>({});
	loaded = $state(false);
	/** Asked for again when next shown: changed while another kind was. */
	stale = true;
	/** The newest request's number: an older one's answer is dropped. */
	asked = 0;
	more = false;
	timer: ReturnType<typeof setTimeout> | null = null;
}

/** A row of the containers' list: a stack's heading, or a container. */
/** A stack's heading, or a container's row; `alt` the second of each pair under its heading, drawn striped. */
export type Entry = { key: string; stack: string } | { key: string; c: Container; alt: boolean };

/** Something to ask before it's done, as the confirm dialog says it. */
export interface Asking extends Question {
	resolve: (yes: boolean) => void;
}

export class ContainersView {
	readonly #area: AreaLeaf;
	readonly #space: ContainersSpace;
	readonly lists: Record<Kind, Listing> = { containers: new Listing(), images: new Listing(), networks: new Listing(), volumes: new Listing() };
	readonly #stop: () => void;

	get area(): AreaLeaf {
		return this.#area;
	}

	get space(): ContainersSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = containersSpace(area);
		this.#stop = onDataChange((c) => this.heard(c));
	}

	destroy(): void {
		this.#stop();
		for (const l of Object.values(this.lists)) if (l.timer) clearTimeout(l.timer);
	}

	get available(): boolean {
		return !!containers.status?.available;
	}

	list = $derived(this.lists[this.space.kind]);
	grouped = $derived(this.space.kind === 'containers' && viewFor(this.area).stacks !== false);
	sort = $derived(this.space.sorts[this.space.kind] ?? { by: '', desc: false });
	show = $derived(this.space.shows[this.space.kind] ?? '');

	/** The containers' rows, under their stacks' headings while grouped; a folded stack's hidden. */
	entries = $derived.by((): Entry[] => {
		const rows = this.lists.containers.rows as Container[];
		if (!this.grouped) return rows.map((c, i) => ({ key: c.id, c, alt: i % 2 === 1 }));
		const folded = new Set(this.space.folded);
		const out: Entry[] = [];
		let last: string | null = null;
		let n = 0;
		for (const c of rows) {
			if (c.project !== last) {
				out.push({ key: `stack:${c.project}`, stack: c.project });
				n = 0;
			}
			last = c.project;
			if (!folded.has(c.project)) out.push({ key: c.id, c, alt: n++ % 2 === 1 });
		}
		return out;
	});

	/** The selected item, as listed. */
	selected = $derived(this.list.rows.find((i) => keyOf(i) === this.space.selected[this.space.kind]));
	// What was inspected last, with the kind and key it was asked for, and the newest request's number.
	#inspected = $state.raw<{ kind: Kind; key: string; item: Inspected } | null>(null);
	#inspecting = 0;
	/** The selected item as inspected for the sidebar, only while it's the kind shown's selected
	    item: switched to another kind, the last kind's isn't drawn as the new kind's while that's
	    asked for (an image read as a container threw). */
	detail = $derived.by(() => {
		const d = this.#inspected;
		return d && d.kind === this.space.kind && d.key === this.space.selected[d.kind] ? d.item : null;
	});
	/** The containers drawn in the list, for their stats. */
	inView = $state.raw<string[]>([]);
	asking = $state<Asking | null>(null);
	/** Which dialog is open: Remove Container's, Pull Image's, New Network's or New Volume's. */
	dialog = $state<'remove' | 'pull' | 'network' | 'volume' | null>(null);
	/** The container Remove Container's dialog is about. */
	removing = $state<Container | null>(null);
	/** The sidebar's name field has the focus to rename the container selected. */
	renaming = $state(false);

	/** The running containers whose CPU and memory show: those in view and the one selected. */
	statsShown = $derived.by(() => {
		const running = new Set((this.lists.containers.rows as Container[]).filter((c) => c.state === 'running').map((c) => c.id));
		const sel = this.space.selected.containers;
		return [...new Set([...(sel && this.space.kind === 'containers' ? [sel] : []), ...(this.space.kind === 'containers' ? this.inView : [])])].filter((id) => running.has(id));
	});

	/** Put a question, resolved once it's answered. */
	ask = (q: Question): Promise<boolean> => new Promise((resolve) => (this.asking = { ...q, resolve }));

	/** Pull an image, its progress shown above the images as a download's is. */
	pull(image: string): void {
		this.setKind('images');
		void pullImage(image);
	}

	/** Every kind asked for again, and whether containers can be reached. */
	async refreshAll(): Promise<void> {
		await loadStatus();
		for (const k of Object.keys(this.lists) as Kind[]) this.lists[k].stale = true;
		if (this.available) await this.load(this.space.kind, true);
		void this.loadDetail();
	}

	select(key: string | null): void {
		this.space.selected = { ...this.space.selected, [this.space.kind]: key ?? undefined };
		if (key && this.space.kind === 'containers') this.space.adding = false;
	}

	setKind(kind: Kind): void {
		if (kind === this.space.kind) return;
		Object.assign(this.space, { kind, query: '', adding: false });
	}

	params(kind: Kind, offset: number, limit: number): Record<string, string | number | boolean> {
		const sort = this.space.sorts[kind] ?? { by: '', desc: false };
		const out: Record<string, string | number | boolean> = { offset, limit, q: this.space.query, sort: sort.by, desc: sort.desc, show: this.space.shows[kind] ?? '' };
		if (kind === 'containers') out.group = this.grouped;
		return out;
	}

	/** Ask for the kind's first page again, or as many as were shown (up to the most at once). */
	async load(kind: Kind = this.space.kind, keep = false): Promise<void> {
		const l = this.lists[kind];
		l.stale = false;
		const n = ++l.asked;
		const limit = keep ? Math.min(MOST, Math.max(PAGE, l.rows.length)) : PAGE;
		const page = await listPage(kind, this.params(kind, 0, limit));
		if (n !== l.asked) return;
		l.loaded = true;
		if (!page) return;
		Object.assign(l, { rows: page.items, total: page.total, counts: page.counts, stacks: page.stacks ?? {} });
	}

	/** The next page, as the list scrolls near its end. */
	async loadMore(): Promise<void> {
		const l = this.list;
		const kind = this.space.kind;
		if (l.more || !l.loaded || l.rows.length >= l.total) return;
		l.more = true;
		const n = l.asked;
		const page = await listPage(kind, this.params(kind, l.rows.length, PAGE));
		l.more = false;
		if (n !== l.asked || !page) return;
		const had = new Set(l.rows.map(keyOf));
		Object.assign(l, { rows: [...l.rows, ...page.items.filter((i) => !had.has(keyOf(i)))], total: page.total, counts: page.counts, stacks: page.stacks ?? l.stacks });
	}

	/** A kind asked for again once changes announced together settle, or when it's next shown. */
	soon(kind: Kind): void {
		const l = this.lists[kind];
		if (l.timer) return;
		l.timer = setTimeout(() => {
			l.timer = null;
			if (kind === this.space.kind && this.available) void this.load(kind, true);
			else l.stale = true;
		}, SETTLE);
	}

	/** One container asked for again and put in its place, when it's among the rows asked for;
	    the list asked for again when it's gone. */
	async refresh(id: string): Promise<void> {
		const l = this.lists.containers;
		const at = l.rows.findIndex((c) => (c as Container).id === id || (c as Container).id.startsWith(id));
		if (at < 0) return;
		const got = await inspect('containers', id);
		if (!got) return this.soon('containers');
		const { inspect: _, ...listed } = got;
		const rows = [...l.rows];
		const now = rows.findIndex((c) => (c as Container).id === (listed as Container).id);
		if (now >= 0) rows[now] = listed;
		l.rows = rows;
	}

	/** The selected item inspected; an older request's answer is dropped. */
	async loadDetail(): Promise<void> {
		const kind = this.space.kind;
		const key = this.space.selected[kind];
		const n = ++this.#inspecting;
		const item = key ? await inspect(kind, key) : null;
		if (n !== this.#inspecting) return;
		this.#inspected = key && item ? { kind, key, item } : null;
	}

	/** A change Docker's events announced, answered by asking again for what it touched. */
	heard(c: DataChange): void {
		if (c.what === '*' || c.what === 'reset') {
			for (const k of Object.keys(this.lists) as Kind[]) this.soon(k);
			return;
		}
		if (c.what !== 'containers' || !c.kind) return;
		if (c.kind === 'daemon') {
			if (c.event === 'back') for (const k of Object.keys(this.lists) as Kind[]) this.soon(k);
			return;
		}
		const sel = this.space.selected[this.space.kind];
		if (c.kind === 'container') {
			const moved = c.event === 'create' || c.event === 'destroy' || c.event === 'rename';
			// The rest count the containers using them.
			if (c.event === 'create' || c.event === 'destroy') for (const k of ['images', 'networks', 'volumes'] as Kind[]) this.lists[k].stale = true;
			// Where it is in the list may change too: narrowed or sorted by its state.
			const placed = !!this.space.shows.containers || this.space.sorts.containers?.by === 'state';
			if (moved || placed) this.soon('containers');
			else if (c.id) void this.refresh(c.id);
		} else if (c.kind === 'network') {
			this.soon('networks');
			if (c.container) void this.refresh(c.container);
		} else if (c.kind === 'image') this.soon('images');
		else if (c.kind === 'volume' && c.event !== 'mount' && c.event !== 'unmount') this.soon('volumes');
		const kindOf = { container: 'containers', image: 'images', network: 'networks', volume: 'volumes' } as const;
		if (kindOf[c.kind] === this.space.kind && sel && c.id && (sel === c.id || c.id.startsWith(sel) || sel.startsWith(c.id) || c.name === sel)) void this.loadDetail();
	}
}

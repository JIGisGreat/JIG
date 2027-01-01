/* A File Browser showing JIG's trash (docs/editors/file-browser/trash.md): its items sorted and
   searched, the selection, the right-click menu, what asks first, and the keys. The Browser makes
   one, and shows it while its area's `trash` is on. */

import { tick } from 'svelte';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import type { PopupMenuItem } from '#lib/components/PopupMenu.svelte';
import { report } from '#lib/app/engine.svelte.ts';
import { nextAfter, pick as pickOne } from '#lib/app/select-many.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { matches } from '#lib/utils/search.ts';
import type ListView from '#lib/components/ListView.svelte';
import type { Browser } from './browser.svelte.ts';
import { baseName, crumbs } from './files.svelte.ts';
import { step } from './list-keys.ts';
import { deleteItems, emptyTrash, loadTrash, restoreItems, trash, type TrashItem } from './trash.svelte.ts';

export type TrashSort = 'name' | 'from' | 'deleted' | 'size';

const names = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

export class TrashView {
	readonly #b: Browser;
	selected = $state<string[]>([]);
	anchor: string | null = null;
	/** The latest deleted first, as it opens. */
	sort = $state<{ by: TrashSort; reverse: boolean }>({ by: 'deleted', reverse: true });
	/** Deleting for good asks first: some items, or with `all` everything (Empty Trash). */
	confirm = $state<{ ids: string[]; all: boolean } | null>(null);
	menu = $state<{ x: number; y: number; item: TrashItem | null } | null>(null);
	/** The list as drawn, and what holds it: for the keys to bring a row into view. */
	list: ListView<TrashItem> | undefined = $state();
	root: HTMLElement | undefined = $state();

	constructor(b: Browser) {
		this.#b = b;
	}

	/** A folder as the breadcrumb says it: `Home › notes`. */
	place(folder: string): string {
		return crumbs(folder, this.#b.files_folder, t('Home', null, 'folder')).map((c) => c.label).join(' › ');
	}

	shown = $derived.by(() => {
		const query = this.#b.space.query;
		const { by, reverse } = this.sort;
		const dir = reverse ? -1 : 1;
		const order: Record<TrashSort, (a: TrashItem, b: TrashItem) => number> = {
			name: (a, b) => names.compare(a.name, b.name),
			from: (a, b) => names.compare(a.folder, b.folder) || names.compare(a.name, b.name),
			deleted: (a, b) => Date.parse(a.deleted) - Date.parse(b.deleted),
			size: (a, b) => (a.size ?? -1) - (b.size ?? -1)
		};
		return trash.items.filter((i) => matches(query, i.name, this.place(i.folder))).sort((a, b) => dir * order[by](a, b));
	});

	picked = $derived(new Set(this.selected));
	chosen = $derived(this.shown.filter((i) => this.picked.has(i.id)));

	sorted(by: string): 'asc' | 'desc' | null {
		return by === this.sort.by ? (this.sort.reverse ? 'desc' : 'asc') : null;
	}

	sortBy(by: string): void {
		const key = by as TrashSort;
		this.sort = key === this.sort.by ? { by: key, reverse: !this.sort.reverse } : { by: key, reverse: key === 'deleted' };
	}

	click(e: MouseEvent, item: TrashItem): void {
		if (e.currentTarget instanceof HTMLElement) e.currentTarget.focus({ preventScroll: true });
		({ keys: this.selected, anchor: this.anchor } = pickOne(e, item.id, this.shown.map((i) => i.id), { keys: this.selected, anchor: this.anchor }));
	}

	openMenu(e: MouseEvent, item: TrashItem | null): void {
		e.preventDefault();
		if (item && !this.picked.has(item.id)) this.selected = [item.id];
		this.menu = { x: e.clientX, y: e.clientY, item };
	}

	/** Restores, staying in the trash; one's toast says where it went, and shows it there. */
	async restore(ids = this.selected): Promise<void> {
		const back = await restoreItems(ids);
		const restored = new Set(ids);
		this.selected = this.selected.filter((id) => !restored.has(id));
		if (back.length === 1) {
			const [path] = back;
			const folder = this.place(path.slice(0, Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\'))) || path);
			toast.info(rpt('Restored “{name}” to {folder}.', { name: baseName(path), folder }), 6000, { label: rpt('Show'), onclick: () => this.reveal(path) });
		} else if (back.length) report('info', rpt(['Restored {n} item.', 'Restored {n} items.'], { n: back.length }), {}, 2500);
	}

	/** Leave the trash for the folder `path` is in, `path` selected. */
	reveal(path: string): void {
		const folder = path.slice(0, Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\'))) || path;
		this.#b.go(folder);
		this.#b.space.selected = [path];
	}

	/** Brings the row `id` into view and gives it focus, if the list had it. */
	async #focus(id: string): Promise<void> {
		this.list?.reveal(this.shown.findIndex((i) => i.id === id));
		await tick();
		this.root?.querySelector<HTMLElement>(`[data-path="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
	}

	/** Restores by a key, the one after then selected, so the keys can go on through the list. */
	async #restoreOn(): Promise<void> {
		const ids = [...this.selected];
		const next = nextAfter(this.shown.map((i) => i.id), ids);
		await this.restore(ids);
		if (!next || !ids.length) return;
		this.selected = [next];
		this.anchor = next;
		await this.#focus(next);
	}

	askDelete(ids = this.selected): void {
		if (ids.length) this.confirm = { ids: [...ids], all: false };
	}

	askEmpty(): void {
		if (trash.items.length) this.confirm = { ids: [], all: true };
	}

	async confirmed(): Promise<void> {
		const c = this.confirm;
		this.confirm = null;
		if (!c) return;
		if (c.all) await emptyTrash();
		else await deleteItems(c.ids);
		this.selected = [];
	}

	menuItems(item: TrashItem | null): PopupMenuItem[] {
		const items: PopupMenuItem[] = [];
		if (item) {
			items.push(
				{ id: 'restore', label: t('Restore'), icon: 'lucide:undo-2' },
				{ id: 'folder', label: t('Show Original Folder'), icon: 'lucide:folder-open', disabled: this.selected.length > 1 },
				{ id: 'delete', label: t('Delete Permanently'), icon: 'lucide:trash-2', keys: t('Delete', null, 'key'), separator: true }
			);
		}
		items.push({ id: 'empty', label: t('Empty Trash'), icon: 'lucide:trash', disabled: !trash.items.length, separator: !!item });
		return items;
	}

	pickItem(item: PopupMenuItem): void {
		const it = this.menu?.item;
		switch (item.id) {
			case 'restore': void this.restore(); break;
			case 'folder': if (it) this.#b.go(it.folder); break;
			case 'delete': this.askDelete(); break;
			case 'empty': this.askEmpty(); break;
		}
	}

	/** The keys over a File Browser showing the trash; whether one was used. `focused`: the row
	    the key was pressed on, acted on when nothing is selected. */
	keydown(e: KeyboardEvent, focused?: string): boolean {
		if (this.confirm || this.menu) return false;
		const key = e.key.toLowerCase();
		if (e.ctrlKey || e.metaKey) return false;
		const to = e.altKey ? null : step(e, this.shown.map((i) => i.id), { keys: this.selected, anchor: this.anchor });
		if (focused && !this.selected.length && (e.key === 'Enter' || e.key === 'Delete' || key === 'x')) this.selected = [focused];
		if (to) {
			this.selected = to.keys;
			this.anchor = to.anchor;
			if (this.root?.contains(document.activeElement)) void this.#focus(to.at);
			else this.list?.reveal(this.shown.findIndex((i) => i.id === to.at));
		} else if (e.altKey && key === 'a') this.selected = [];
		else if (e.altKey && e.key === 'ArrowLeft') this.#b.back();
		else if (e.altKey) return false;
		else if (e.key === 'Enter') void this.#restoreOn();
		else if (e.key === 'Delete' || key === 'x') this.askDelete();
		else if (key === 'a') this.selected = this.shown.map((i) => i.id);
		else if (key === 'r') void loadTrash();
		else if (key === 't') this.#b.places = !this.#b.places;
		else if (e.key === 'Backspace') this.#b.back();
		else return false;
		return true;
	}
}

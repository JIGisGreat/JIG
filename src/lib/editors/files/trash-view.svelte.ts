/* A File Browser showing JIG's trash (docs/editors/file-browser/trash.md): its items sorted and
   searched, the selection, the right-click menu, what asks first, and the keys. The Browser makes
   one, and shows it while its area's `trash` is on. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import type { PopupMenuItem } from '#lib/components/PopupMenu.svelte';
import { pick as pickOne } from '#lib/app/select-many.ts';
import { matches } from '#lib/utils/search.ts';
import type { Browser } from './browser.svelte.ts';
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

	constructor(b: Browser) {
		this.#b = b;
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
		return trash.items.filter((i) => matches(query, i.name, i.from)).sort((a, b) => dir * order[by](a, b));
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

	async restore(ids = this.selected): Promise<void> {
		const back = await restoreItems(ids);
		this.selected = this.selected.filter((id) => !ids.includes(id));
		// One restored is shown where it went.
		if (back.length === 1) this.reveal(back[0]);
	}

	/** Leave the trash for the folder `path` is in, `path` selected. */
	reveal(path: string): void {
		const folder = path.slice(0, Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\'))) || path;
		this.#b.go(folder);
		this.#b.space.selected = [path];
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

	/** The keys over a File Browser showing the trash; whether one was used. */
	keydown(e: KeyboardEvent): boolean {
		if (this.confirm || this.menu) return false;
		const key = e.key.toLowerCase();
		if (e.ctrlKey || e.metaKey) return false;
		if (e.altKey && key === 'a') this.selected = [];
		else if (e.altKey && e.key === 'ArrowLeft') this.#b.back();
		else if (e.altKey) return false;
		else if (e.key === 'Delete' || key === 'x') this.askDelete();
		else if (key === 'a') this.selected = this.shown.map((i) => i.id);
		else if (key === 'r') void loadTrash();
		else if (key === 't') this.#b.places = !this.#b.places;
		else if (e.key === 'Backspace') this.#b.back();
		else return false;
		return true;
	}
}

/* One Database editor's state (docs/editors/database.md): the table shown and its page of records,
   the columns, the selected record (or one followed by a link), and what acts on records.
   DatabaseEditor.svelte makes one per area; its menus and keys are in `database-menus.ts`. */

import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { keptPx } from '#lib/app/interface.svelte.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { nextAfter } from '#lib/app/select-many.ts';
import {
	columnsOf, createRecord, database, deleteRecords, deleteTable, duplicateRecord, getRecord, listRecords, tablesOf, whereOf,
	type Condition, type DatabaseName, type DbRecord, type Page
} from './database.svelte.ts';

export interface DbSpace extends Record<string, unknown> {
	database:   DatabaseName;
	table:      string | null;
	mode:       'records' | 'query' | 'graph';
	selected:   string | null;
	/** With `selected`, the other records selected on the page. */
	picked?:    string[];
	tables:     boolean;
	sidebar:    boolean;
	order:      string;
	desc:       boolean;
	page:       number;
	search:     string;
	conditions: Condition[];
	query:      string;
	/** Where the Graph view starts: a record's id, or a table's name. */
	graph_from?: string | null;
	readonly:   boolean;
	recent:     string[];
	/** Columns given a width, in pixels, by table (`user:notes`). */
	widths:     Record<string, Record<string, number>>;
	/** Columns hidden, by table: every field shows until hidden, new ones too. */
	hidden:     Record<string, string[]>;
}

export const PAGE_SIZE = 50;

export class DatabaseView {
	readonly #area: AreaLeaf;
	readonly #space: DbSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	/** The area's state for the Database editor, kept with the layout. */
	get space(): DbSpace {
		return this.#space;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = area_space<DbSpace>(area, 'database', () => ({
			database: 'user', table: null, mode: 'records', selected: null, tables: true, sidebar: true,
			order: '', desc: false, page: 1, search: '', conditions: [],
			query: '', readonly: true, recent: [], widths: {}, hidden: {}
		}));
		this.pk = new Picking(this.#space, () => this.ids);
	}

	/** The records selected on the page (docs/editors/window/area-header.md#selecting-many). */
	readonly pk: Picking;

	info = $derived(database.info);
	ready = $derived(this.info?.status === 'ready');
	/** JIG's own tables, or any on a wall display
	 * (docs/editors/dashboard/wall-display.md#editors-on-a-wall). */
	readonly = $derived(this.space.database === 'system' || onWall());
	table_info = $derived(this.space.table ? tablesOf(this.space.database).find((t) => t.name === this.space.table) : undefined);

	/** A table that's gone (deleted here or elsewhere): show the first one there is. */
	keepTable(): void {
		const { space } = this;
		if (!database.loaded || !this.info) return;
		if (space.table && this.table_info) return;
		const first = tablesOf('user')[0] ?? tablesOf('system')[0];
		const db: DatabaseName = tablesOf('user')[0] ? 'user' : 'system';
		if (space.table !== (first?.name ?? null)) {
			space.table = first?.name ?? null;
			space.database = db;
			space.page = 1;
		}
	}

	// ── The page of records ─────────────────────────────────────────────────

	page = $state<Page | null>(null);
	page_error = $state<string | null>(null);
	#asked = 0;

	#where_key = $derived(JSON.stringify(whereOf(this.space.conditions)));
	/** The filter's conditions that name a field. */
	active_conditions = $derived(this.space.conditions.filter((c) => c.field.trim()).length);

	/** Ask for the page shown; what it reads, it's asked again when that changes. */
	loadPage(): void {
		const { space } = this;
		void database.changes;
		const table = space.table;
		const request = {
			table: table ?? '', database: space.database, where: JSON.parse(this.#where_key), order: space.order,
			desc: space.desc, limit: PAGE_SIZE, start: (space.page - 1) * PAGE_SIZE, search: space.search
		};
		if (!table || !this.ready || space.mode !== 'records') return;
		const n = ++this.#asked;
		listRecords(request).then(
			(p) => { if (n === this.#asked) { this.page = p; this.page_error = null; } },
			(e) => { if (n === this.#asked) { this.page = null; this.page_error = e instanceof Error ? e.message : String(e); } }
		);
	}

	records = $derived(this.page?.records ?? []);
	ids = $derived(this.records.map((r) => r.id));
	/** Every record selected, when several are. */
	chosenRecords = $derived(this.records.filter((r) => this.pk.marked.has(r.id)));
	pages = $derived(Math.max(1, Math.ceil((this.page?.total ?? 0) / PAGE_SIZE)));
	// Every field found on the page, and those shown: all but the ones hidden, the id always.
	all_columns = $derived(columnsOf(this.records));
	table_id = $derived(`${this.space.database}:${this.space.table}`);
	hidden = $derived(this.space.hidden[this.table_id] ?? []);
	widths = $derived(this.space.widths[this.table_id] ?? {});
	columns = $derived(this.all_columns.filter((c) => c === 'id' || !this.hidden.includes(c)));

	// A record shown in the sidebar that isn't on this page (a link followed).
	followed = $state<DbRecord | null>(null);
	selected = $derived(this.records.find((r) => r.id === this.space.selected) ?? (this.followed?.id === this.space.selected ? this.followed : undefined));

	/** Keep a followed record current as things change. */
	keepFollowed(): void {
		void database.changes;
		const id = this.space.selected;
		if (!id || !this.ready || this.records.some((r) => r.id === id)) return;
		getRecord(id, this.space.database).then((r) => (this.followed = r), () => (this.followed = null));
	}

	// ── Navigation ───────────────────────────────────────────────────────────

	showTable(db: DatabaseName, table: string): void {
		const { space } = this;
		if (space.database === db && space.table === table) return;
		space.database = db;
		space.table = table;
		space.page = 1;
		space.selected = null;
		space.picked = [];
		space.order = '';
		space.desc = false;
		space.conditions = [];
		space.search = '';
		if (space.mode === 'graph') space.graph_from = table;
		else space.mode = 'records';
	}

	/** Show a record by id: its table, and it in the sidebar; in the Graph view, the graph from it. */
	follow(id: string): void {
		const { space } = this;
		const table = id.slice(0, id.indexOf(':'));
		if (!table) return;
		if (space.mode === 'graph' && this.drawn(id)) {
			space.selected = id;
			space.sidebar = true;
			return;
		}
		if (space.mode === 'graph') return this.graphFrom(id);
		const db: DatabaseName = tablesOf(space.database).some((t) => t.name === table) ? space.database : 'user';
		this.showTable(db, table);
		space.selected = id;
		space.sidebar = true;
	}

	/** Records, Query or Graph; the graph starts from the record selected, else the table. */
	setMode(mode: DbSpace['mode']): void {
		const { space } = this;
		if (mode === 'graph' && space.mode !== 'graph') space.graph_from = space.selected ?? space.table;
		space.mode = mode;
	}

	/** Whether the Graph view draws a record or an edge: it says, while it's shown. */
	drawn: (id: string) => boolean = () => false;

	/** The Graph view from a record, it selected. */
	graphFrom(id: string): void {
		const { space } = this;
		space.mode = 'graph';
		space.graph_from = id;
		space.selected = id;
		space.sidebar = true;
	}

	sortBy(key: string): void {
		const { space } = this;
		if (space.order === key) {
			if (space.desc) {
				space.order = '';
				space.desc = false;
			} else space.desc = true;
		} else {
			space.order = key;
			space.desc = false;
		}
		space.page = 1;
	}

	resizeColumn(field: string, width: number | null): void {
		const { [field]: _, ...rest } = this.widths;
		this.space.widths = { ...this.space.widths, [this.table_id]: width === null ? rest : { ...rest, [field]: keptPx(width) } };
	}

	// ── Records and tables ───────────────────────────────────────────────────

	confirm_table = $state<string | null>(null);
	/** The record Relate… is open for, from the Record menu or a right-click. */
	relating = $state<string | null>(null);

	async newRecord(table = this.space.table): Promise<void> {
		const { space } = this;
		if (!table || this.readonly) return;
		const made = await createRecord(table, {});
		if (!made) return;
		if (table !== space.table) this.showTable('user', table);
		space.selected = made.id;
		space.sidebar = true;
		this.followed = made;
	}

	remove(r: DbRecord | undefined): void {
		if (!r || this.readonly) return;
		const { records } = this;
		const i = records.findIndex((x) => x.id === r.id);
		const next = records[i + 1] ?? records[i - 1];
		this.space.selected = next ? next.id : null;
		void deleteRecords([r]);
	}

	/** Delete every record selected, one undo step. */
	removeMany(): void {
		const rs = this.chosenRecords;
		if (!rs.length || this.readonly) return;
		this.pk.clear();
		this.space.selected = nextAfter(this.ids, rs.map((r) => r.id));
		void deleteRecords(rs);
	}

	async duplicate(r: DbRecord | undefined): Promise<void> {
		if (!r || this.readonly) return;
		const made = await duplicateRecord(r);
		if (made) {
			this.space.selected = made.id;
			this.followed = made;
		}
	}

	async reallyDeleteTable(): Promise<void> {
		const name = this.readonly ? null : this.confirm_table;
		this.confirm_table = null;
		if (name && (await deleteTable(name)) && this.space.table === name) {
			this.space.table = null;
			this.space.selected = null;
		}
	}
}

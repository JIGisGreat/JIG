/* What the Database editor's Graph view shows (docs/editors/database.md#graph): from a record, it
   and the records its edges reach; from a table, its records and those theirs reach; from a table
   of edges, its edges and their ends. A record double-clicked adds its own. At most GRAPH_CAP
   records, those left out counted. Read again as the database changes, the records opened kept. */

import { edgesOf, getRecord, listRecords, tablesOf, type DatabaseName, type DbRecord, type Related } from './database.svelte.ts';

/** The most records drawn: past a few hundred a graph is a ball, and the layout slows. */
export const GRAPH_CAP = 300;

export const tableOf = (id: string) => id.slice(0, id.indexOf(':'));

/** One reading: the records (null while only the id is known, as an edge's end is) and edges. */
class Drawn {
	records = new Map<string, DbRecord | null>();
	edges = new Map<string, DbRecord>();
	left = 0;

	get room(): number {
		return GRAPH_CAP - this.records.size;
	}

	/** A record, if there's room, else counted as left out. */
	put(id: string, r: DbRecord | null): boolean {
		if (this.records.has(id)) {
			if (r) this.records.set(id, r);
			return true;
		}
		if (this.room <= 0) return void this.left++, false;
		this.records.set(id, r);
		return true;
	}

	/** What Get Related found: its records while there's room, and the edges between those drawn. */
	add(found: Related | null): void {
		if (!found) return;
		for (const r of found.records) this.put(r.id, r);
		this.left += found.left;
		for (const e of found.edges) if (this.records.has(String(e.in)) && this.records.has(String(e.out))) this.edges.set(e.id, e);
	}
}

export class GraphData {
	records = $state.raw<Map<string, DbRecord | null>>(new Map());
	edges = $state.raw<Map<string, DbRecord>>(new Map());
	/** Records found but not drawn, for the cap. */
	left = $state(0);
	error = $state<string | null>(null);
	loading = $state(false);

	#asked = 0;
	#key = '';
	/** Records double-clicked, whose neighbours are added, kept while the start is. */
	#opened: string[] = [];

	/** Show the graph from `from`, a record's id or a table's name, in `db`. */
	async load(from: string, db: DatabaseName): Promise<void> {
		const key = `${db}|${from}`;
		if (key !== this.#key) [this.#key, this.#opened] = [key, []];
		const n = ++this.#asked;
		this.loading = true;
		try {
			const d = new Drawn();
			if (from.includes(':')) await this.#fromRecord(d, from, db);
			else await this.#fromTable(d, from, db);
			for (const id of this.#opened) if (d.records.has(id)) d.add(await edgesOf(id, db, Math.max(1, d.room)));
			if (n !== this.#asked) return;
			[this.records, this.edges, this.left, this.error] = [d.records, d.edges, d.left, null];
		} catch (e) {
			if (n === this.#asked) [this.records, this.edges, this.error] = [new Map(), new Map(), e instanceof Error ? e.message : String(e)];
		} finally {
			if (n === this.#asked) this.loading = false;
		}
	}

	/** Add a record's neighbours, as the records double-clicked are. */
	async open(id: string, db: DatabaseName): Promise<void> {
		if (this.#opened.includes(id)) return;
		this.#opened.push(id);
		const n = ++this.#asked;
		const d = new Drawn();
		[d.records, d.edges, d.left] = [new Map(this.records), new Map(this.edges), this.left];
		try {
			d.add(await edgesOf(id, db, Math.max(1, d.room)));
		} catch {
			return;
		}
		if (n === this.#asked) [this.records, this.edges, this.left] = [d.records, d.edges, d.left];
	}

	async #fromRecord(d: Drawn, id: string, db: DatabaseName): Promise<void> {
		d.put(id, await getRecord(id, db));
		d.add(await edgesOf(id, db, GRAPH_CAP - 1));
	}

	async #fromTable(d: Drawn, table: string, db: DatabaseName): Promise<void> {
		// A table of edges is drawn as its edges between their ends, half the room each way.
		const relation = !!tablesOf(db).find((x) => x.name === table)?.relation;
		const page = await listRecords({ table, database: db, limit: GRAPH_CAP / 2 });
		if (!page) return;
		const left = page.total - page.records.length;
		if (relation) {
			for (const e of page.records) {
				if (d.put(String(e.in), null) && d.put(String(e.out), null)) d.edges.set(e.id, e);
			}
			// The edges left out, which have records of their own.
			d.left += left;
			return;
		}
		for (const r of page.records) d.put(r.id, r);
		d.left += left;
		if (page.records.length) d.add(await edgesOf(page.records.map((r) => r.id), db, d.room));
	}
}

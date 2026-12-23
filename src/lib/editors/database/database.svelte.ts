/* The database (docs/architecture/database/README.md) as the Database editor sees it: which database, its
   status and tables, shared by every Database editor and followed through `changed` announcements.
   Record changes made here are undo steps (docs/editors/window/saving-and-undo.md#undo); undoing a delete puts the
   record back with its id. Deleting a table, Execute and Import aren't steps. */

import { engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { engineText, type EngineMessage } from '#lib/app/errors.ts';
import { askFirst } from '#lib/app/asking.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import type { Condition } from './conditions.ts';

export type DatabaseName = 'user' | 'system';

export interface TableInfo {
	name: string;
	count: number;
	relation: boolean;
	schemafull: boolean;
}

export interface DatabaseInfo {
	kind: 'own' | 'server';
	/** The folder, or the server's address. */
	location: string;
	user: string;
	/** `installing`: JIG's own server, on a first start; `moving`: its folder, which
	 * SurrealDB 2 wrote, moved to 3. */
	status: 'ready' | 'busy' | 'installing' | 'moving' | 'error' | 'closed';
	error: string | null;
	error_said?: EngineMessage | null;
	tables: Record<DatabaseName, TableInfo[]>;
}

/** A field's SurrealDB type, when JSON can't hold it. */
export type Kind = 'link' | 'datetime' | 'uuid' | 'duration' | 'decimal' | 'bytes' | 'geometry' | 'table';

/** A record as JSON. `$kinds` names the top-level fields holding a type JSON can't. */
export interface DbRecord {
	id: string;
	$kinds?: Record<string, Kind>;
	[field: string]: unknown;
}

export { COMPARISONS, type Condition } from './conditions.ts';

export interface Statement {
	ok: boolean;
	result: unknown;
	error: string | null;
	/** The engine's own refusal as a message, beside its English (`error`). */
	error_said?: EngineMessage | null;
	time: string | null;
}

export const database = $state<{ info: DatabaseInfo | null; loaded: boolean; error: string | null; changes: number }>({
	info: null,
	loaded: false,
	error: null,
	// Counts changes from anywhere, so record views know to read their page again.
	changes: 0
});

export const tablesOf = (db: DatabaseName) => database.info?.tables[db] ?? [];

// ── Requests ─────────────────────────────────────────────────────────────────

async function call<T>(method: string, path: string, body?: unknown, quiet = false): Promise<T | null> {
	return engineCall<T>(method, path, body, { quiet, rethrow: quiet, record: 'database' });
}

let loading: Promise<void> | null = null;

/** Read the database's status and tables. A load already on its way is shared, unless `fresh`: after
    a change made here, one that started before it would miss it. While JIG's own server installs,
    the engine announces when it's done, either way, and the load that follows shows it. */
export async function loadDatabase(fresh = false): Promise<void> {
	if (fresh && loading) await loading;
	loading ??= (async () => {
		try {
			const res = await fetch('/api/database');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			database.info = await res.json();
			database.error = null;
		} catch (e) {
			database.error = e instanceof Error ? e.message : String(e);
		} finally {
			database.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

/** Try Again: install JIG's own server now if it failed a moment ago, rather than after the
    engine's wait. */
export async function retryDatabase(): Promise<void> {
	if (loading) await loading;
	const info = await engineCall<DatabaseInfo>('POST', '/api/database/retry');
	if (info) database.info = info;
}

export const recordUrl = (id: string) => `/api/database/record?id=${encodeURIComponent(id)}`;

/** Fields as they're written back: links, dates and the rest tagged with their type, so they
    stay links and dates. */
export function tagged(r: DbRecord): Record<string, unknown> {
	const out: Record<string, unknown> = {};
	for (const [k, v] of Object.entries(r)) {
		if (k === 'id' || k === '$kinds') continue;
		const kind = r.$kinds?.[k];
		out[k] = kind && kind !== 'geometry' && kind !== 'table' && v != null ? { [`$${kind}`]: v } : v;
	}
	return out;
}

export interface Page {
	records: DbRecord[];
	total: number;
}

export interface PageRequest {
	table: string;
	database: DatabaseName;
	where?: unknown;
	order?: string;
	desc?: boolean;
	limit?: number;
	start?: number;
	search?: string;
}

// Reads, though they're POSTs: not counted as saving.
export const listRecords = (req: PageRequest, quiet = true) => engineCall<Page>('POST', '/api/database/list', req, { quiet, rethrow: quiet });

export const getRecord = (id: string, db: DatabaseName = 'user') =>
	call<DbRecord>('GET', `${recordUrl(id)}&database=${db}`, undefined, true);

/** Conditions as the engine takes them; values typed as they look (numbers, true, false). */
export function whereOf(conditions: Condition[]): unknown[] {
	return conditions
		.filter((c) => c.field.trim())
		.map((c) => ({ field: c.field.trim(), op: c.op, value: parseValue(c.value) }));
}

/** Text typed into a filter or a cell, as the value it looks like. */
export function parseValue(text: string): unknown {
	const trimmed = text.trim();
	if (trimmed === 'true') return true;
	if (trimmed === 'false') return false;
	if (trimmed === 'null') return null;
	if (trimmed !== '' && !Number.isNaN(Number(trimmed))) return Number(trimmed);
	return text;
}

// ── Changes ──────────────────────────────────────────────────────────────────

function changedHere(): Promise<void> {
	database.changes++;
	return loadDatabase(true);
}

export async function createTable(name: string): Promise<string | null> {
	const made = await call<{ name: string }>('POST', '/api/database/tables', { name });
	if (!made) return null;
	// Listed before it's shown, or the editor would find it missing.
	await changedHere();
	history.push({
		name: t('New Table'),
		undo: async () => {
			await call('DELETE', `/api/database/tables/${encodeURIComponent(made.name)}`, undefined, true);
			changedHere();
		},
		redo: async () => {
			await call('POST', '/api/database/tables', { name: made.name }, true);
			changedHere();
		}
	});
	return made.name;
}

/** Delete a table and its records. Not an undo step: the editor asks first. */
export async function deleteTable(name: string): Promise<boolean> {
	const done = await call('DELETE', `/api/database/tables/${encodeURIComponent(name)}`);
	if (done) changedHere();
	return !!done;
}

/** A new record; undoing deletes it. */
export async function createRecord(table: string, data: Record<string, unknown>, name = t('New Record')): Promise<DbRecord | null> {
	const made = await call<DbRecord>('POST', '/api/database/records', { table, data });
	if (!made) return null;
	changedHere();
	const fields = tagged(made);
	history.push({
		name,
		undo: async () => {
			await call('DELETE', recordUrl(made.id), undefined, true);
			changedHere();
		},
		redo: async () => {
			await call('POST', '/api/database/records', { id: made.id, data: fields }, true);
			changedHere();
		}
	});
	return made;
}

/** Set fields (null removes one); undoing sets them back. */
export async function updateRecord(r: DbRecord, changes: Record<string, unknown>, name = t('Change Record')): Promise<DbRecord | null> {
	const was = tagged(r);
	const before: Record<string, unknown> = {};
	for (const k of Object.keys(changes)) before[k] = k in was ? was[k] : null;
	const changed = await call<DbRecord>('PATCH', recordUrl(r.id), changes);
	if (!changed) return null;
	changedHere();
	const apply = async (c: Record<string, unknown>) => {
		await call('PATCH', recordUrl(r.id), c, true);
		changedHere();
	};
	history.push({ name, undo: () => apply(before), redo: () => apply(changes) });
	return changed;
}

/** Replace all of a record's fields (Raw JSON); undoing puts the old ones back. */
export async function replaceRecord(r: DbRecord, data: Record<string, unknown>): Promise<DbRecord | null> {
	const was = tagged(r);
	const changed = await call<DbRecord>('PUT', recordUrl(r.id), data);
	if (!changed) return null;
	changedHere();
	const apply = async (d: Record<string, unknown>) => {
		await call('PUT', recordUrl(r.id), d, true);
		changedHere();
	};
	history.push({ name: t('Edit Record'), undo: () => apply(was), redo: () => apply(data) });
	return changed;
}

/** Delete records; undoing puts them back with their ids. */
export async function deleteRecords(records: DbRecord[]): Promise<void> {
	if (!records.length || !(await history.mayDelete(records.length))) return;
	const gone: DbRecord[] = [];
	for (const r of records) {
		const res = await call<DbRecord>('DELETE', recordUrl(r.id));
		if (res) gone.push(res);
	}
	if (!gone.length) return;
	changedHere();
	history.push({
		name: gone.length > 1 ? t('Delete Records') : t('Delete Record'),
		deletes: true,
		undo: async () => {
			for (const r of gone) await call('POST', '/api/database/records', { id: r.id, data: tagged(r) }, true);
			changedHere();
		},
		redo: async () => {
			for (const r of gone) await call('DELETE', recordUrl(r.id), undefined, true);
			changedHere();
		}
	});
}

export const duplicateRecord = (r: DbRecord) => createRecord(r.id.split(':')[0], tagged(r), t('Duplicate Record'));

/** Run SurrealQL: Query only reads; Execute can change anything and isn't an undo step. */
export async function runSurrealQL(query: string, readonly: boolean): Promise<{ statements: Statement[] } | { error: string }> {
	try {
		const out = readonly
			? await engineCall<{ statements: Statement[] }>('POST', '/api/database/query', { query, variables: {} }, { quiet: true, rethrow: true })
			: await call<{ statements: Statement[] }>('POST', '/api/database/execute', { query, variables: {} }, true);
		if (!readonly) changedHere();
		return out ?? { error: rpt('No answer') };
	} catch (e) {
		return { error: e instanceof Error ? e.message : String(e) };
	}
}

export async function exportDatabase(path: string): Promise<void> {
	const out = await engineCall<{ path: string }>('POST', '/api/database/export', { path });
	if (out) report('info', rpt('Exported the database to {path}', { path: out.path }));
}

/** Import a `.surql` file, all or nothing. Not an undo step. */
/** Import Database (docs/architecture/database/records.md#operations): the file is run as it is,
    so what it does beyond tables and records (events, functions, statements that change
    records) is said first, and run only once the user goes on, as a package's Import dialog
    lists what can act. */
export async function importDatabase(path: string): Promise<void> {
	const checked = await call<{ acts: string; said: EngineMessage | null }>('POST', '/api/database/import', { path, check: true });
	if (!checked) return;
	if (checked.acts && !(await askFirst({
		title: t('Run This File as It Is?'),
		description: t('{file} does more than add tables and records. As a backup’s database it would be refused: {why}. Import Database runs it as it is, with every right over your database, so what it defines can act on every later change. Run it only if you made it, or trust whoever did.', { file: path.split('/').pop() ?? path, why: engineText(checked.acts, checked.said) }),
		label: t('Run as It Is'),
		danger: true
	}))) return;
	const out = await call<{ statements: number }>('POST', '/api/database/import', { path });
	if (!out) return;
	changedHere();
	report('info', rpt(['Imported {name}: {n} statement', 'Imported {name}: {n} statements'], { name: path.split('/').pop() ?? path, n: out.statements }));
}

// ── Edges (docs/architecture/database/records.md#edges) ─────────────────────────────

/** An edge from one record to another in a table of edges; undoing deletes it. */
export async function relateRecords(from: string, table: string, to: string, data: Record<string, unknown> = {}): Promise<DbRecord | null> {
	const made = await call<DbRecord>('POST', '/api/database/relate', { from, table, to, data });
	if (!made) return null;
	changedHere();
	history.push({
		name: t('Relate Records'),
		undo: async () => {
			await call('DELETE', recordUrl(made.id), undefined, true);
			changedHere();
		},
		redo: async () => {
			await call('POST', '/api/database/relate', { from, to, id: made.id, data: edgeFields(made) }, true);
			changedHere();
		}
	});
	return made;
}

/** Delete a table's edges from one record to another (either may be empty, for any); undoing
    puts each back with its id. */
export async function unrelateRecords(from: string, table: string, to: string): Promise<DbRecord[]> {
	const out = await call<{ edges: DbRecord[] }>('POST', '/api/database/unrelate', { from, table, to });
	const gone = out?.edges ?? [];
	if (!gone.length) return gone;
	changedHere();
	history.push({
		name: t('Unrelate'),
		undo: async () => {
			for (const e of gone) await call('POST', '/api/database/relate', { from: e.in, to: e.out, id: e.id, data: edgeFields(e) }, true);
			changedHere();
		},
		redo: async () => {
			await call('POST', '/api/database/unrelate', { from, table, to }, true);
			changedHere();
		}
	});
	return gone;
}

export type Related = { records: DbRecord[]; edges: DbRecord[]; more: boolean; left: number };

/** A record's edges, or several's, and the records at their other ends, both ways, without their embeddings (`brief`): the sidebar's and the Graph view's. */
export const edgesOf = (id: string | string[], db: DatabaseName, limit = 100) =>
	engineCall<Related>('POST', '/api/database/related', { id, database: db, direction: 'both', limit, brief: true }, { quiet: true, rethrow: true });

/** An edge: a record with links at both ends. */
export const isEdge = (r: DbRecord) => r.$kinds?.in === 'link' && r.$kinds?.out === 'link';

/** An edge's own fields, tagged, without its ends. */
function edgeFields(e: DbRecord): Record<string, unknown> {
	const { in: _from, out: _to, ...rest } = tagged(e);
	return rest;
}

// ── Showing values ───────────────────────────────────────────────────────────

/** A vector: a list of numbers long enough to be an embedding. */
export const isVector = (v: unknown): v is number[] => Array.isArray(v) && v.length > 8 && v.every((x) => typeof x === 'number');

/** A value in one line, for a table cell: short JSON for objects and lists, and a vector by its
    length and first few numbers. */
export function short(v: unknown): string {
	if (v === null || v === undefined) return '';
	if (isVector(v)) return `[${v.length}] ${v.slice(0, 3).map((x) => +x.toFixed(3)).join(', ')}, …`;
	if (typeof v === 'object') {
		const text = JSON.stringify(v);
		return text.length > 80 ? `${text.slice(0, 79)}…` : text;
	}
	return String(v);
}

/** The columns for some records: id first, then every field found, in the order first seen. Query
    results may not have ids. */
export function columnsOf(records: Record<string, unknown>[]): string[] {
	const seen = new Set<string>();
	if (records.some((r) => 'id' in r)) seen.add('id');
	for (const r of records) for (const k of Object.keys(r)) if (k !== '$kinds') seen.add(k);
	return [...seen];
}

// ── Following changes ────────────────────────────────────────────────────────

let pending: ReturnType<typeof setTimeout> | undefined;

onDataChange((c) => {
	if (!database.loaded) return;
	// The database settings are environment variables: a change reconnects.
	if (c.what !== 'database' && c.what !== '*' && c.what !== 'environment') return;
	clearTimeout(pending);
	pending = setTimeout(() => {
		database.changes++;
		void loadDatabase();
	}, 150);
});

/* The Imports list (docs/library/sharing/importing.md#the-imports-list), for Preferences › Imports:
   every import but a backup, its things with their states, and Reset, Remove and Forget. The engine
   keeps the list and does the work (`operations/import_list.py`); none of it is an undo step. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';

export type ThingState = 'unchanged' | 'changed' | 'removed';

/** Something else here that names one of an import's things, which Remove would leave with it
    missing. */
export interface ImportUser {
	kind: string;
	id: string;
	name: string;
}

export interface ImportedThing {
	/** `<kind>/<id>`, as Reset takes it. */
	ref: string;
	kind: string;
	id: string;
	name: string;
	/** It replaced one that was here, which Remove puts back. */
	replaced: boolean;
	state: ThingState;
	locked?: boolean;
	/** Only from `getImport`. */
	used_by?: ImportUser[];
}

export interface ImportRecord {
	id: string;
	/** ISO 8601, UTC. */
	when: string;
	name: string;
	fingerprint: string;
	kind: '' | 'share';
	conflict: string;
	keep_automations: boolean;
	keep_approvals: boolean;
	/** Bytes, the copies it keeps included. */
	size: number;
	things: ImportedThing[];
}

interface Named {
	kind: string;
	name: string;
}

export async function listImports(): Promise<ImportRecord[]> {
	return (await api<{ imports: ImportRecord[] }>('/api/imports')).imports;
}

/** One import, with what else here uses each of its things. */
export function getImport(id: string): Promise<ImportRecord> {
	return api<ImportRecord>(`/api/imports/${encodeURIComponent(id)}`);
}

const names = (list: Named[]) => listOf(list.map((x) => t('“{name}”', { name: x.name })));
/** Each with the engine's reason it was left: “Calm” (it's locked). */
const reasons = (list: (Named & { why: string })[]) => listOf(list.map((x) => t('“{name}” ({why})', { name: x.name, why: x.why })));

/** Bring things (by ref; all when none) back as they arrived. */
export async function resetImport(rec: ImportRecord, refs: string[] = []): Promise<boolean> {
	try {
		const done = await api<{ reset: Named[]; skipped: (Named & { why: string })[] }>(`/api/imports/${encodeURIComponent(rec.id)}/reset`, {
			method: 'POST',
			body: JSON.stringify({ things: refs })
		});
		const said = done.reset.length ? rpt('Reset {names} as imported.', { names: names(done.reset) }) : rpt('Nothing to reset.');
		const skipped = done.skipped.length ? rpt('Left {names}.', { names: reasons(done.skipped) }) : '';
		report('info', [said, skipped].filter(Boolean).join(' '), {}, 4000);
		return true;
	} catch (e) {
		report('error', rpt("Couldn't reset “{name}”: {error}", { name: rec.name, error: message(e) }));
		return false;
	}
}

/** Undo an import: what it added deleted, what it replaced put back. */
export async function removeImport(rec: ImportRecord): Promise<boolean> {
	try {
		const done = await api<{ removed: Named[]; put_back: Named[]; kept: (Named & { why: string })[] }>(
			`/api/imports/${encodeURIComponent(rec.id)}`,
			{ method: 'DELETE' }
		);
		const parts = [
			done.removed.length ? rpt('Deleted {names}.', { names: names(done.removed) }) : '',
			done.put_back.length ? rpt('Put back {names}.', { names: names(done.put_back) }) : '',
			done.kept.length ? rpt('Kept {names}.', { names: reasons(done.kept) }) : ''
		].filter(Boolean);
		report('info', [rpt('Removed the import “{name}”.', { name: rec.name }), ...parts].join(' '), {}, 5000);
		return true;
	} catch (e) {
		report('error', rpt("Couldn't remove “{name}”: {error}", { name: rec.name, error: message(e) }));
		return false;
	}
}

/** Drop the record and its copies, leaving the things as they are. */
export async function forgetImport(rec: ImportRecord): Promise<boolean> {
	try {
		await api(`/api/imports/${encodeURIComponent(rec.id)}/forget`, { method: 'POST' });
		return true;
	} catch (e) {
		report('error', rpt("Couldn't forget “{name}”: {error}", { name: rec.name, error: message(e) }));
		return false;
	}
}

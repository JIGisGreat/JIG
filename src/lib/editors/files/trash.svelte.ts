/* JIG's trash (docs/editors/file-browser/trash.md): what's deleted in JIG, as the engine lists
   it, read again when it's announced as changed while a File Browser shows it, and what's done
   to it: restoring, deleting for good and emptying it. None of it is an undo step, as no file
   operation is. */

import { onDataChange } from '#lib/app/engine.svelte.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { coalesced } from '#lib/utils/coalesced.ts';
import type { Browser } from './browser.svelte.ts';
import { failed } from './files.svelte.ts';

/** An item in the trash (`operations/trash.py`'s `_shown`). */
export interface TrashItem {
	id: string;
	name: string;
	/** Its whole path where it was, and the folder it was in. */
	from: string;
	folder: string;
	/** When it was deleted, ISO 8601. */
	deleted: string;
	kind: 'file' | 'folder' | 'link';
	size: number | null;
	/** Where it is in the trash. */
	path: string;
}

export const trash = $state<{ items: TrashItem[]; kept_days: number; loaded: boolean; busy: boolean }>({
	items: [],
	kept_days: 30,
	loaded: false,
	busy: false
});

/** Reads what's in the trash, once at a time however often it's asked. */
export const loadTrash = coalesced(async () => {
	try {
		const r = await api<{ items: TrashItem[]; kept_days: number }>('/api/files/trash');
		trash.items = r.items;
		trash.kept_days = r.kept_days;
		trash.loaded = true;
	} catch (e) {
		failed(e, (error) => rpt("Couldn't list the trash: {error}", { error }));
	}
});

/** Follows the trash while something shows it: from an `$effect`, which ends it. */
export function followTrash(): () => void {
	void loadTrash();
	return onDataChange((c) => {
		if (c.what === 'trash' || c.what === '*' || c.what === 'reset') void loadTrash();
	});
}

/** A slow deletion, said in the File Browser it was asked in until it's done. */
export const working = $state<{ of: Browser | null; say: string }>({ of: null, say: '' });

/** Says `say` there if what's started now takes more than a moment; call what's returned once
    it's done. */
export function underWay(of: Browser, say: string): () => void {
	const slow = setTimeout(() => Object.assign(working, { of, say }), 400);
	return () => {
		clearTimeout(slow);
		if (working.of === of) Object.assign(working, { of: null, say: '' });
	};
}

async function busy<T>(run: () => Promise<T>): Promise<T | undefined> {
	trash.busy = true;
	try {
		return await run();
	} finally {
		trash.busy = false;
	}
}

/** Puts items back where they came from; where they went. */
export async function restoreItems(ids: string[]): Promise<string[]> {
	if (!ids.length) return [];
	try {
		const r = await busy(() => api<{ paths: string[] }>('/api/files/trash/restore', { method: 'POST', body: JSON.stringify({ ids }) }));
		return r?.paths ?? [];
	} catch (e) {
		failed(e, (error) => rpt("Couldn't restore: {error}", { error }));
		return [];
	} finally {
		void loadTrash();
	}
}

export async function deleteItems(ids: string[]): Promise<void> {
	if (!ids.length) return;
	try {
		await busy(() => api('/api/files/trash/delete', { method: 'POST', body: JSON.stringify({ ids }) }));
	} catch (e) {
		failed(e, (error) => rpt("Couldn't delete it for good: {error}", { error }));
	} finally {
		void loadTrash();
	}
}

export async function emptyTrash(): Promise<void> {
	try {
		await busy(() => api('/api/files/trash', { method: 'DELETE' }));
	} catch (e) {
		failed(e, (error) => rpt("Couldn't empty the trash: {error}", { error }));
	} finally {
		void loadTrash();
	}
}

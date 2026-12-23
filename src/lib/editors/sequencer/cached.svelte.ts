/* What strips ask of the engine about their files, kept for the session (docs/editors/sequencer.md):
   each key's value asked for once, the first time it's wanted, and forgotten when its file
   changes, so it's asked again the next time it's drawn. Each file's changes are counted too, for
   an address the browser should ask anew (`frames.svelte.ts`). Every Video Sequencer and Timeline
   showing a file shares what's kept. */

import { SvelteMap } from 'svelte/reactivity';
import { onDataChange } from '#lib/app/engine.svelte.ts';

export interface Cached<T> {
	/** Key `key`'s value, asked of `ask` the first time it's wanted, and again when `stale` says
	    so; undefined until it comes. `ask` doesn't throw: it gives what to keep when it fails. */
	get(key: string, ask: () => Promise<T>, stale?: (value: T) => boolean): T | undefined;
	/** What's kept for key `key` now, without asking for it. */
	peek(key: string): T | undefined;
	/** How often key `key`'s file has changed this session. */
	changes(key: string): number;
}

/** A strip's path names a file from the files folder, an announcement in full. */
const names = (paths: string[], path: string) => paths.some((p) => p === path || p.endsWith(`/${path}`));

/** A cache whose keys name their files by `pathOf` (the key itself when it's a path). */
export function cached<T>(pathOf: (key: string) => string = (key) => key): Cached<T> {
	const got = new SvelteMap<string, T>();
	const asking = new Set<string>();
	const changed = new SvelteMap<string, number>();
	const wanted = (key: string, stale?: (value: T) => boolean) =>
		!asking.has(key) && (!got.has(key) || (stale?.(got.get(key) as T) ?? false));

	async function fetchOne(key: string, ask: () => Promise<T>): Promise<void> {
		asking.add(key);
		try {
			got.set(key, await ask());
		} finally {
			asking.delete(key);
		}
	}

	onDataChange((c) => {
		// `*`, back from a restart: any file may have changed meanwhile.
		const all = c.what === '*';
		if (!all && (c.what !== 'files' || !c.paths?.length)) return;
		for (const key of new Set([...got.keys(), ...changed.keys()])) {
			if (!all && !names(c.paths ?? [], pathOf(key))) continue;
			got.delete(key);
			changed.set(key, (changed.get(key) ?? 0) + 1);
		}
	});

	return {
		get(key, ask, stale) {
			// Asked after it's drawn, as what's kept can't change while it's being drawn.
			if (wanted(key, stale)) queueMicrotask(() => { if (wanted(key, stale)) void fetchOne(key, ask); });
			return got.get(key);
		},
		peek: (key) => got.get(key),
		changes: (key) => changed.get(key) ?? 0
	};
}

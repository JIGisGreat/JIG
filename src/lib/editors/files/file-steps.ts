/* An undo step over a file an engine operation changed: the Video Sequencer's, the Timeline's
   and the Spreadsheet's edits (docs/editors/sequencer.md#editing). The file is kept as it was
   before the change and as the change left it, each with its hash, and undoing writes the one
   before back only while the file is still the one after (`expect`), and redoing the other way:
   a change made since, by a node or another program, is left as it is and the step refused
   (H97). */

import { engineCallOrThrow } from '#lib/app/engine.svelte.ts';
import { follow } from '#lib/app/writes-under-way.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { baseName, q } from './files.svelte.ts';

/** A file's bytes and their SHA-256, as the engine hashes them. */
export interface FileState {
	bytes: Blob;
	hash: string;
}

export async function fileState(path: string): Promise<FileState> {
	// One read, its hash of the very bytes sent: hashed apart, a write landing between the two
	// would leave a hash of the newer file, and undo would write over it.
	const res = await fetch(`/api/files/raw?${q({ path, sha256: true })}`);
	const hash = res.headers.get('x-sha256');
	if (!res.ok || !hash) throw new Error(rpt("Couldn't read {name}", { name: baseName(path) }));
	return { bytes: await res.blob(), hash };
}

/** Write `to` over the file while it's `from`; the engine refuses (`changed`) when it isn't. */
const writeOver = (path: string, from: FileState, to: FileState) =>
	engineCallOrThrow('PUT', `/api/files/raw?${q({ path, overwrite: 'true', expect: from.hash })}`, to.bytes);

/** What a change made to a file needs for its undo step. */
export interface FileStep<T> {
	/** What `send` gave. */
	made: T;
	undo: () => Promise<unknown>;
	redo: () => Promise<unknown>;
	/** The bytes kept, both copies. */
	size: number;
}

/** Make a change to the file at `path` by `send`, the file kept from before and after it. Its
    undo and redo write through `turn`, the editor's queue of changes to the file. */
export async function fileStep<T>(path: string, send: () => Promise<T>, turn: <U>(job: () => Promise<U>) => Promise<U>): Promise<FileStep<T>> {
	const before = await fileState(path);
	// Followed as the write it is until the file's read after it, so Ctrl+Z pressed meanwhile
	// waits for this step rather than undoing the one before (B65).
	const [made, after] = await follow((async () => {
		const made = await send();
		return [made, await fileState(path)] as const;
	})());
	return {
		made,
		undo: () => turn(() => writeOver(path, after, before)),
		redo: () => turn(() => writeOver(path, before, after)),
		size: before.bytes.size + after.bytes.size
	};
}

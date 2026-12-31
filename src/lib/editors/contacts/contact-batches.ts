/* Many contacts deleted or moved at once (docs/editors/contacts.md#at-scale): a batch of ids to
   a request, since a browser refuses thousands made together, and one undo step. */

import { report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { call } from './contacts.svelte.ts';

/** A contact as it was, which Restore Contacts takes. */
type Was = { id: string; address_book: string; vcf: string };

/** Contacts sent in one request: the engine's most (`MOST_BY_ID`), and about as many
    characters of vCard. */
const MOST_SENT = 500;
const MOST_VCF = 16_000_000;

/** `items` in runs the engine takes in one request. */
function* batches<T>(items: T[], size: (item: T) => number = () => 0): Generator<T[]> {
	let run: T[] = [];
	let total = 0;
	for (const item of items) {
		if (run.length && (run.length === MOST_SENT || total + size(item) > MOST_VCF)) {
			yield run;
			run = [];
			total = 0;
		}
		run.push(item);
		total += size(item);
	}
	if (run.length) yield run;
}

/** Put contacts back as they were (an undo step's, which rethrows). */
async function restore(previous: Was[]): Promise<void> {
	for (const part of batches(previous, (p) => p.vcf.length)) await call('POST', '/api/contacts/restore', { previous: part }, true);
}

/** Delete or move many contacts, a batch of ids to a request, as one undo step `name` covering
    those done; `failed` says how many weren't, and why. */
async function inBatches(path: string, ids: string[], more: Record<string, string>, name: string, deletes: boolean, failed: (n: number, error: string) => string): Promise<void> {
	const into = history.into;
	const previous: Was[] = [];
	let sent = 0;
	try {
		for (const part of batches(ids)) {
			previous.push(...(await call<{ previous: Was[] }>('POST', path, { ...more, contacts: part }, true))!.previous);
			sent += part.length;
		}
	} catch (e) {
		report('error', failed(ids.length - sent, message(e)));
	}
	if (!previous.length) return;
	const done = previous.map((p) => p.id);
	history.push({
		name,
		deletes,
		size: previous.reduce((n, p) => n + p.vcf.length, 0),
		undo: () => restore(previous),
		redo: async () => {
			for (const part of batches(done)) await call('POST', path, { ...more, contacts: part }, true);
		}
	}, into);
}

/** Delete contacts, as one undo step. */
export async function deleteContacts(ids: string[], name?: string): Promise<void> {
	if (!ids.length || !(await history.mayDelete(ids.length === 1 && name ? name : ids.length))) return;
	await inBatches('/api/contacts/delete', ids, {}, ids.length > 1 ? t('Delete Contacts') : t('Delete Contact'), true,
		(n, error) => rpt(['{n} contact wasn’t deleted: {error}', '{n} contacts weren’t deleted: {error}'], { n, error }));
}

/** Move contacts to an address book, as one undo step. */
export const moveContacts = (ids: string[], book: string) =>
	inBatches('/api/contacts/move', ids, { address_book: book }, ids.length > 1 ? t('Move Contacts') : t('Move Contact'), false,
		(n, error) => rpt(['{n} contact wasn’t moved: {error}', '{n} contacts weren’t moved: {error}'], { n, error }));

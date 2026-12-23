/* A dashboard's writes in order, each with the revision it must still find
   (docs/architecture/operations/how-it-works.md#whole-document-writes). A change made here
   expects the revision the editor shows; its undo and redo expect the one this window's own last
   write left, so a change another window, an agent or a node made since is never undone with it:
   the engine refuses (`changed`) and the step is left where it was. */

import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { ApiError, message } from '#lib/app/errors.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { own, type DashboardInfo } from './dashboards.svelte.ts';

/** The revision each dashboard had after this window's own last write to it. */
export const mine = new Map<string, string>();

const turns = new Map<string, Promise<unknown>>();

/** Run `job` after the dashboard's earlier writes have answered, so each sends the revision the
    one before left rather than one already out of date. */
export function inTurn<T>(id: string, job: () => Promise<T>): Promise<T> {
	const run = (turns.get(id) ?? Promise.resolve()).then(job);
	turns.set(id, run.catch(() => undefined));
	return run;
}

/** One change sent expecting `revision`. A dashboard written since is left as it is, and said so;
    it's shown again as it is now (the caller reloads). Null when it wasn't made. */
export async function change(id: string, changes: Record<string, unknown>, revision: string | undefined): Promise<DashboardInfo | null> {
	try {
		return await engineCall<DashboardInfo>('PATCH', `/api/dashboards/${id}`, { ...changes, expect: revision }, { record: 'dashboards', quiet: true, rethrow: true });
	} catch (e) {
		const elsewhere = e instanceof ApiError && e.code === 'changed';
		report(elsewhere ? 'warning' : 'error', elsewhere ? t('The dashboard was changed elsewhere (another tab, an agent or a node), so your change wasn’t saved. It was reloaded.') : message(e));
		return null;
	}
}

/** An undo or a redo: the dashboard must still be as this window's last write left it, else the
    step is refused (it throws, and the history says so) rather than undoing another's change. */
export function stepWrite(id: string, body: Record<string, unknown>): Promise<void> {
	return inTurn(id, async () => {
		const done = await engineCall<DashboardInfo>('PATCH', `/api/dashboards/${id}`, { ...body, expect: mine.get(id) }, { record: 'dashboards', quiet: true, rethrow: true });
		if (done) own(done);
	});
}

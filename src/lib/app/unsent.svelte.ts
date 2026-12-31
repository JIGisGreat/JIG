/* Removing an account's calendar, address book or task list while it has changes its server
   hasn't taken (docs/communication/calendar/syncing.md): the engine sends them first and
   refuses with `unsent` when it can't, so the window asks (`UnsentDialog.svelte`, mounted once)
   and, told to, deletes it with `discard`, losing them. */

import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { ApiError, message } from '#lib/app/errors.ts';

export const unsent = $state<{ name: string; count: number; why: string; answer: ((discard: boolean) => void) | null }>({
	name: '',
	count: 0,
	why: '',
	answer: null
});

function ask(name: string, count: number, why: string): Promise<boolean> {
	unsent.answer?.(false);
	return new Promise((resolve) => {
		Object.assign(unsent, { name, count, why });
		unsent.answer = (discard) => {
			unsent.answer = null;
			resolve(discard);
		};
	});
}

/** DELETE `url`, asking first whether to lose changes not yet sent when the engine refuses for
    them. The engine's answer once it's gone, else null. */
export async function deleteSyncedFirst<T = object>(url: string, name: string, record: string): Promise<T | null> {
	try {
		return await engineCall<T>('DELETE', url, undefined, { quiet: true, rethrow: true, record });
	} catch (e) {
		if (!(e instanceof ApiError && e.code === 'unsent')) {
			report('error', message(e));
			return null;
		}
		if (!(await ask(name, Number(e.info.unsent) || 0, e.message))) return null;
		return engineCall<T>('DELETE', `${url}?discard=true`, undefined, { record });
	}
}

/** `fn`, a deletion, with `id` among `state.deleting` until it ends, so its list shows it going. */
export async function whileDeleting<T>(state: { deleting: string[] }, id: string, fn: () => Promise<T>): Promise<T> {
	state.deleting = [...state.deleting, id];
	try {
		return await fn();
	} finally {
		state.deleting = state.deleting.filter((d) => d !== id);
	}
}

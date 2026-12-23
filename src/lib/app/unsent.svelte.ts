/* Removing an account's calendar, address book or task list while it has changes its server
   hasn't taken (docs/communication/calendar.md#syncing): the engine sends them first and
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
    them. True once it's gone. */
export async function deleteSyncedFirst(url: string, name: string, record: string): Promise<boolean> {
	try {
		await engineCall('DELETE', url, undefined, { quiet: true, rethrow: true, record });
		return true;
	} catch (e) {
		if (!(e instanceof ApiError && e.code === 'unsent')) {
			report('error', message(e));
			return false;
		}
		if (!(await ask(name, Number(e.info.unsent) || 0, e.message))) return false;
		return (await engineCall('DELETE', `${url}?discard=true`, undefined, { record })) !== null;
	}
}

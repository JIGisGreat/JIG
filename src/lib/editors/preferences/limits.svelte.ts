/* Preferences › Account › Limits (docs/architecture/safeguards/what-goes-out.md#the-limits): the
   limits on what goes out, read and changed through the account's endpoints alone. Raising any
   asks for the password and a code again, or with sign-in off the user's confirmation; the
   engine refuses a value past its ceiling whatever the page sends. */

import { engineCallOrThrow as call, onDataChange } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';

export interface Limits {
	rate: number;
	connections: number;
	refusals: number;
	hosts: number;
	failures: number;
	mail: number;
	recipients: number;
	tokens: number;
	searches: number;
	robots: boolean;
}

export type LimitName = Exclude<keyof Limits, 'robots'>;

export interface LimitsShown {
	limits: Limits;
	defaults: Limits;
	floors: Record<LimitName, number>;
	ceilings: Record<LimitName, number>;
	/** Today's use of each paid service (`tokens:<kind>:<host>`, `searches`), and each mail
	    account's recipients from runs and tokens in the last hour, with `names` for each key and
	    account: the service's connections, the account's name. */
	today: { day: string; used: Record<string, number>; mail: Record<string, number>; names: Record<string, string> };
	/** Whether raising one asks for the password and a code: sign-in is on, with an account. */
	asks_password: boolean;
}

export const limits = $state<{ shown: LimitsShown | null; error: string | null }>({ shown: null, error: null });

export async function loadLimits(): Promise<void> {
	try {
		limits.shown = await call<LimitsShown>('GET', '/api/account/limits');
		limits.error = null;
	} catch (e) {
		limits.error = message(e);
	}
}

/** Whether `next` loosens any of the limits now: a number higher, or robots.txt not followed. */
export function raises(now: Limits, next: Limits): boolean {
	return (Object.keys(now) as (keyof Limits)[]).some((k) => (k === 'robots' ? now.robots && !next.robots : next[k] > now[k]));
}

/** Save them: with the password and a code when raising and they're asked for, or `confirm`
    when sign-in is off. Errors are the caller's, to show and try again. */
export async function saveLimits(next: Limits, extra: { password?: string; code?: string; confirm?: boolean } = {}): Promise<void> {
	limits.shown = await call<LimitsShown>('PUT', '/api/account/limits', { limits: next, ...extra });
}

onDataChange((c) => {
	if (['limits', 'reset', '*'].includes(c.what) && limits.shown) void loadLimits();
});

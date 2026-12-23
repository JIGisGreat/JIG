/* Info's Security source (docs/architecture/safeguards/automated-attacks.md#the-security-log):
   the security log the engine keeps, read once it's shown, then followed through the entries the
   engine sends a signed-in browser as they happen (it is in no other log). Only the engine writes
   it, and nothing here clears it: Clear Log empties JIG's log alone. */

import { engineCall, onSecurity } from '#lib/app/engine.svelte.ts';
import type { LogEntry } from '#lib/app/log-entry.ts';
import { mergeSecurity } from './security-merge.ts';

/** The source's id in an Info area's state, beside the containers'. */
export const SECURITY = 'jig:security';

const MOST = 1000;
const state = $state<{ read: LogEntry[]; live: LogEntry[] }>({ read: [], live: [] });

onSecurity((e) => {
	const live = [...state.live, e];
	state.live = live.length > MOST ? live.slice(live.length - MOST) : live;
});

/** Read it again from the engine: as it's shown, and as the window reconnects. */
export async function loadSecurity(): Promise<void> {
	const got = await engineCall<{ entries: Omit<LogEntry, 'key'>[] }>('GET', '/api/account/security-log');
	if (got) state.read = got.entries.map((e, i) => ({ ...e, key: `r${i}` }));
}

/** What it holds, the oldest first: what was read, then what's come live since. */
export function securityEntries(): LogEntry[] {
	return mergeSecurity(state.read, state.live);
}

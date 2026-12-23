/* Info's Security source's list (docs/architecture/safeguards/automated-attacks.md#the-security-log):
   what was read from the engine, then what's come live since, an entry in both counted once (the
   same time and message). Logic only, with no runes, tested beside it. */

import type { LogEntry } from '../../app/log-entry.ts';

const same = (e: Pick<LogEntry, 'time' | 'message'>) => `${e.time}|${e.message}`;

/** The entries read and then the live ones not read already, the oldest first, each with a key
    of its own. */
export function mergeSecurity(read: Omit<LogEntry, 'key'>[], live: Omit<LogEntry, 'key'>[]): LogEntry[] {
	const known = new Set(read.map(same));
	const since = live.filter((e) => !known.has(same(e)) && known.add(same(e)));
	return [...read, ...since].map((e, i) => ({ ...e, key: `s${i}` }));
}

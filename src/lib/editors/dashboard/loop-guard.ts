/* A cap on what a value starts by itself (docs/editors/dashboard/wiring.md#wires). Loops are refused
   when wiring is made, but an interface that changes later (a widget's inputs, an event) can make
   wiring that reads its own result, which would run for ever, on a wall display too. A placement
   a changed value has run `MOST_RUNS` times in `WINDOW_MS` is stopped, until the dashboard is
   shown again. */

export const MOST_RUNS = 12;
export const WINDOW_MS = 10_000;

export class LoopGuard {
	private runs = new Map<string, number[]>();
	private stopped = new Set<string>();

	/** Whether `key` may run again at `now` (ms). Past the cap it is stopped for good, and
	    `allow` says so once, by returning `'stopped'` the first time. */
	allow(key: string, now: number): boolean | 'stopped' {
		if (this.stopped.has(key)) return false;
		const recent = (this.runs.get(key) ?? []).filter((t) => now - t < WINDOW_MS);
		if (recent.length >= MOST_RUNS) {
			this.stopped.add(key);
			this.runs.delete(key);
			return 'stopped';
		}
		recent.push(now);
		this.runs.set(key, recent);
		return true;
	}
}

/* The engine writes under way, which undo and redo wait for
   (docs/editors/window/saving-and-undo.md#undo): a change's step is pushed once its request
   answers, so Ctrl+Z pressed before then would undo the step before it (B65). Every write is
   followed, however it's sent (`engineCall`, a workflow's `api`, or a plain `fetch`), by following
   `fetch` itself (B72). */

const underWay = new Set<Promise<unknown>>();

/** Follow a promise as a write under way until it settles. */
export function follow<T>(call: Promise<T>): Promise<T> {
	underWay.add(call);
	void call.finally(() => underWay.delete(call)).catch(() => undefined);
	return call;
}

function isWrite(input: RequestInfo | URL, init?: RequestInit): boolean {
	const method = (init?.method ?? (input instanceof Request ? input.method : 'GET')).toUpperCase();
	if (method === 'GET' || method === 'HEAD') return false;
	const url = input instanceof Request ? input.url : String(input);
	const base = typeof location !== 'undefined' ? location.origin : 'http://localhost';
	const at = new URL(url, base);
	return at.origin === base && at.pathname.startsWith('/api/');
}

/** Wrap `scope.fetch` so each write to the engine is followed until its answer has arrived whole:
    its body is read from a copy, so the caller's own read of it resolves at once after. */
export function followFetch(scope: { fetch: typeof fetch }): void {
	const send = scope.fetch;
	scope.fetch = (input, init) => {
		const call = send.call(scope, input, init);
		if (!isWrite(input, init)) return call;
		follow(call.then((res) => res.clone().arrayBuffer()));
		return call;
	};
}

const turn = () => new Promise<void>((done) => setTimeout(done, 0));

/** Once the writes under way now have answered and their callers have gone on (a turn after,
    when the steps they push are in), and any those started too; or once `ms` has passed, so a
    slow one (a sync, mail being sent) doesn't hold undo up for long. */
export async function writesLanded(ms = 2000): Promise<void> {
	const end = Date.now() + ms;
	while (underWay.size) {
		const left = end - Date.now();
		if (left <= 0) return;
		let timer: ReturnType<typeof setTimeout> | undefined;
		const late = new Promise<void>((done) => (timer = setTimeout(done, left)));
		await Promise.race([Promise.allSettled([...underWay]), late]);
		clearTimeout(timer);
		await turn();
	}
}

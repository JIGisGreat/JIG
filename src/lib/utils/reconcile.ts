/* State made what a new value is by changing only what differs (B90): a draft's change, undone
   or redone, sets the one property that changed rather than replacing every component, so only
   what reads that property is worked out again. Objects in a list that have an `id` are matched
   by it, so one moved or with another added before it stays the same object. Plain JSON-shaped
   values, as a document is; no runes, so it works on `$state` proxies and plain objects alike. */

type Obj = Record<string, unknown>;

const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const idOf = (v: unknown): unknown => (isObj(v) ? v.id : undefined);

/** `into` changed in place to be `from`, and returned, when both are objects or both lists;
    otherwise `from`, for the caller to put where `into` was. */
export function reconcile(into: unknown, from: unknown): unknown {
	if (Array.isArray(into) && Array.isArray(from)) {
		reconcileList(into, from);
		return into;
	}
	if (isObj(into) && isObj(from)) {
		for (const k of Object.keys(into)) if (!(k in from)) delete into[k];
		for (const [k, v] of Object.entries(from)) {
			const was = into[k];
			const now = reconcile(was, v);
			if (now !== was || !(k in into)) into[k] = now;
		}
		// In `from`'s order too: a draft is compared with what was saved as JSON. A `$state` proxy
		// keeps a key's place when it's deleted and set again (a record's field renamed in place,
		// E141), so one still out of order is replaced by `from`, for the caller to put in its place.
		const order = Object.keys(from);
		const unordered = () => Object.keys(into).some((k, i) => k !== order[i]);
		if (unordered()) {
			for (const k of order) {
				const v = into[k];
				delete into[k];
				into[k] = v;
			}
			if (unordered()) return from;
		}
		return into;
	}
	return from;
}

function reconcileList(into: unknown[], from: unknown[]): void {
	const byId = new Map<unknown, unknown>();
	for (const v of into) {
		const id = idOf(v);
		if (id !== undefined && !byId.has(id)) byId.set(id, v);
	}
	const used = new Set<unknown>();
	const next = from.map((v, i) => {
		const id = idOf(v);
		// By id when it has one, each old one taken once; by place when it hasn't.
		const was = id === undefined ? (idOf(into[i]) === undefined ? into[i] : undefined) : byId.get(id);
		if (was !== undefined && isObj(was)) {
			if (used.has(was)) return v;
			used.add(was);
		}
		return reconcile(was, v);
	});
	for (let i = 0; i < next.length; i++) if (into[i] !== next[i] || i >= into.length) into[i] = next[i];
	if (into.length !== next.length) into.length = next.length;
}

/* This page's half of its session (docs/architecture/sign-in/sessions.md#sessions). A browser
   sends JIG's cookie to every program serving on the same host name, whatever its port, so the
   cookie alone isn't a session: signing in also gives a key, kept here in `localStorage`, which a
   browser keeps apart for each origin, port included, and sent with every request to the engine
   as `X-JIG-Session` (`sendSessionKey`, which follows `fetch` itself, however it's called) and
   with a WebSocket as one of the protocols it offers (`socketProtocols`). What can't send a header,
   a picture's address, is let in by the cookie alone, only to read pictures. */

export const KEY_HEADER = 'x-jig-session';
const STORED = 'jig.session';

/** The key, or empty before signing in (or in a page that can't keep one). */
export function sessionKey(): string {
	try {
		return localStorage.getItem(STORED) ?? '';
	} catch {
		return '';
	}
}

/** Keep the key a sign-in or setup gave, or forget it with none. */
export function keepSessionKey(key: string | null | undefined): void {
	try {
		if (key) localStorage.setItem(STORED, key);
		else localStorage.removeItem(STORED);
	} catch {
		// Storage refused: the page signs in again when it loads.
	}
}

/** Whether a request goes to the engine: this page's own origin, under `/api`. */
function toEngine(input: RequestInfo | URL): boolean {
	const url = input instanceof Request ? input.url : String(input);
	const base = typeof location !== 'undefined' ? location.origin : 'http://localhost';
	const at = new URL(url, base);
	return at.origin === base && (at.pathname === '/api' || at.pathname.startsWith('/api/'));
}

/** Wrap `scope.fetch` so each request to the engine carries the key. */
export function sendSessionKey(scope: { fetch: typeof fetch }): void {
	const send = scope.fetch;
	scope.fetch = (input, init) => {
		const key = sessionKey();
		if (!key || !toEngine(input)) return send.call(scope, input, init);
		const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined));
		if (!headers.has(KEY_HEADER)) headers.set(KEY_HEADER, key);
		return send.call(scope, input, { ...init, headers });
	};
}

/** The protocols a WebSocket to the engine offers: `jig`, which the engine accepts with, and the
    key's. None before signing in. */
export function socketProtocols(): string[] {
	const key = sessionKey();
	return key ? ['jig', `jig-session.${key}`] : [];
}

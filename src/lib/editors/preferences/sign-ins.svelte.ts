/* Preferences › Account's lists (docs/architecture/sign-in/README.md): the browsers signed in, each
   ended on its own, and the API tokens, made (shown once) and revoked, another browser's ending
   and a token's revoking given the password and a code again. The account's other
   requests are `#lib/app/account/account.svelte.ts`'. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { engineCallOrThrow as call } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';

export interface SessionRow {
	id: string;
	/** Seconds since the epoch. */
	made: number;
	used: number;
	/** The browser's user agent, as it said when signing in. */
	browser: string;
	/** It in a few words, "Firefox on Linux", as the engine names it (`browser_name`). */
	name: string;
	address: string;
	/** This browser's. */
	current: boolean;
}

export interface TokenRow {
	id: string;
	name: string;
	made: number;
	used: number | null;
}

export const signIns = $state<{ sessions: SessionRow[]; tokens: TokenRow[]; error: string | null }>({
	sessions: [],
	tokens: [],
	error: null
});

export async function loadSignIns(): Promise<void> {
	try {
		[signIns.sessions, signIns.tokens] = await Promise.all([
			call<SessionRow[]>('GET', '/api/account/sessions'),
			call<TokenRow[]>('GET', '/api/account/tokens')
		]);
		signIns.error = null;
	} catch (e) {
		signIns.error = message(e);
	}
}

/** Signs that browser out; this one's signs out here (the caller shows sign-in). Another's is
    given the password and a code again. */
export async function endSession(id: string, password = '', code = ''): Promise<void> {
	await call('DELETE', `/api/account/sessions/${encodeURIComponent(id)}`, password ? { password, code } : undefined);
	signIns.sessions = signIns.sessions.filter((s) => s.id !== id);
}

/** A new token, given the password and a code again: the token itself, shown this once. */
export async function makeToken(name: string, password: string, code: string): Promise<string> {
	const made = await call<TokenRow & { token: string }>('POST', '/api/account/tokens', { name, password, code });
	const { token, ...row } = made;
	signIns.tokens = [...signIns.tokens, row];
	return token;
}

/** Given the password and a code again. */
export async function revokeToken(id: string, password: string, code: string): Promise<void> {
	await call('DELETE', `/api/account/tokens/${encodeURIComponent(id)}`, { password, code });
	signIns.tokens = signIns.tokens.filter((t) => t.id !== id);
}

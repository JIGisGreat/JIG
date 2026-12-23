/* Accounts on other services (docs/communication/accounts.md), as Preferences › Connections › Accounts shows and
   edits them. A password's or client secret's value is never here: only its variable's name and
   whether it's set; the value is set as that environment variable. Refresh tokens stay in the
   engine. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { engineText, failure, message } from '#lib/app/errors.ts';
import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';

export interface Account {
	id: string;
	name: string;
	kind: string;
	email: string;
	/** What it's used for: calendars, contacts, mail. */
	uses: string[];
	caldav: string;
	carddav: string;
	/** Mail's servers: imaps:// or imap:// (STARTTLS), smtps:// or smtp:// (STARTTLS). */
	imap: string;
	smtp: string;
	/** Or JMAP's, used for mail in place of both when it's given: https://host, or its session's URL. */
	jmap: string;
	/** Empty for its email address. */
	username: string;
	/** The variable holding its password; empty for none. */
	password: string;
	client_id: string;
	/** The variable holding its client secret; empty for none. */
	client_secret: string;
	/** The kind's name. */
	label: string;
	oauth: boolean;
	/** The username it signs in with. */
	login: string;
	password_set: boolean;
	client_secret_set: boolean;
	signed_in: boolean;
	/** What it still needs. */
	status: 'needs_sign_in' | 'no_password' | null;
	/** Its calendars left out of JIG; `what` is `tasks` for a calendar's task list. */
	left_out: { url: string; name: string; what?: 'tasks' }[];
}

export interface AccountKind {
	kind: string;
	label: string;
	oauth: boolean;
	uses: string[];
	hint: string;
	// Its calendars and contacts are reached through Microsoft Graph, with no CalDAV or CardDAV address.
	graph: boolean;
}

export interface AccountTest {
	ok: boolean;
	message: string;
	calendars?: number | null;
	address_books?: number | null;
	folders?: number | null;
}

export type AccountChanges = Partial<Pick<Account, 'name' | 'email' | 'uses' | 'caldav' | 'carddav' | 'imap' | 'smtp' | 'jmap' | 'username' | 'password' | 'client_id' | 'client_secret'>>;

export const accounts = $state<{ list: Account[]; kinds: AccountKind[]; loaded: boolean; error: string | null }>({
	list: [],
	kinds: [],
	loaded: false,
	error: null
});

export async function loadAccounts(): Promise<void> {
	try {
		const res = await fetch('/api/accounts');
		if (!res.ok) throw new Error(`engine responded ${res.status}`);
		const body = await res.json();
		accounts.list = body.accounts;
		accounts.kinds = body.kinds;
		accounts.error = null;
	} catch (e) {
		accounts.error = message(e);
	} finally {
		accounts.loaded = true;
	}
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T | null> {
	try {
		const res = await fetch(path, {
			method,
			headers: body ? { 'content-type': 'application/json', ...clientHeaders } : clientHeaders,
			...(body ? { body: JSON.stringify(body) } : {})
		});
		if (!res.ok) {
			const detail = (await res.json().catch(() => null))?.detail;
			throw new Error(typeof detail === 'string' ? detail : `engine responded ${res.status}`);
		}
		return await res.json();
	} catch (e) {
		report('error', rpt("Couldn't change the account: {error}", { error: message(e) }));
		return null;
	}
}

function put(a: Account): void {
	const i = accounts.list.findIndex((x) => x.id === a.id);
	accounts.list = i < 0 ? [...accounts.list, a] : accounts.list.map((x) => (x.id === a.id ? a : x));
}

const url = (id: string) => `/api/accounts/${encodeURIComponent(id)}`;

export async function addAccount(kind: string, email: string): Promise<Account | null> {
	const made = await send<Account>('POST', '/api/accounts', { kind, email });
	if (made) put(made);
	return made;
}

export async function changeAccount(id: string, changes: AccountChanges): Promise<void> {
	const now = await send<Account>('PATCH', url(id), changes);
	if (now) put(now);
}

export async function removeAccount(id: string): Promise<void> {
	if (await send('DELETE', url(id))) accounts.list = accounts.list.filter((a) => a.id !== id);
}

/** Whether it signs in, and what it found or what went wrong. */
export async function testAccount(id: string): Promise<AccountTest> {
	try {
		const res = await fetch(`${url(id)}/test`, { method: 'POST', headers: clientHeaders });
		const body = await res.json().catch(() => null);
		// What it found or what went wrong, translated from the engine's message.
		if (res.ok) return { ...body, message: engineText(body.message, body.said, t.engine) };
		return { ok: false, message: (await failure(res, body)).message };
	} catch (e) {
		return { ok: false, message: message(e) };
	}
}

/** Where the service sends the browser back to: this window's address, which must be one of the
    client's redirects. */
export const callback = () => `${location.origin}/api/accounts/oauth/callback`;

/** Opens the service's consent page in a new tab. The tab is opened first, while the click still
    counts, so a pop-up blocker lets it through; the account is signed in once the user agrees. */
export async function signIn(id: string): Promise<void> {
	const tab = window.open('', '_blank');
	const got = await send<{ url: string }>('POST', `${url(id)}/sign-in`, { address: location.origin });
	if (!tab) {
		if (got) location.assign(got.url);
		return;
	}
	if (!got) {
		tab.close();
		return;
	}
	tab.opener = null;
	tab.location.href = got.url;
}

// Changed by a workflow, a sign-in finished in another tab, or a variable set: read them again.
onDataChange((c) => {
	if (['accounts', 'environment', '*'].includes(c.what) && accounts.loaded) void loadAccounts();
});

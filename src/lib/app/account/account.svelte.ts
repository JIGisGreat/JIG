/* The account as the editor sees it (docs/architecture/sign-in/README.md): whether setup is needed,
   whether this browser is signed in, whether the secrets are locked, and the requests the setup
   page, the sign-in page and the locked bar make. A 401 from any request (`failure`, told by the
   handler registered here) or the event socket closing with 4401 (`engine.svelte.ts`) calls
   `signedOut`, which shows the sign-in page in place of the window; signing in brings the window
   back, its open documents as they were. */

import { message, setSignedOutHandler } from '../errors.ts';
import { connectEvents, engineCallOrThrow } from '../engine.svelte.ts';
import { toasts } from '#lib/state/toast.svelte.ts';
import { keepSessionKey } from './session-key.ts';

export interface AccountState {
	setup: boolean;
	/** Setup is for a new authenticator: `jig reset-password --authenticator` removed the
	    account's (docs/architecture/sign-in/account.md#recovery). */
	authenticator_removed: boolean;
	signed_in: boolean;
	username: string | null;
	/** Whether the secrets are locked: told only signed in (false until then). */
	locked: boolean;
	/** A peer that sent a proxy's headers JIG doesn't believe from it, so every visitor through it
	    counts as one address (docs/architecture/sign-in/signing-in.md#wrong-tries): signed in only. */
	untrusted_proxy: string | null;
	authentication: boolean;
	key_file: boolean;
	/** Whether Delete Everything asks for the authenticator's code rather than its words typed:
	    sign-in on, with an authenticator. */
	confirm_with_code: boolean;
	/** This start of the engine's, an id: a new one shows the locked bar again after Later. */
	start: string;
	/** Reached from another machine over plain HTTP: the sign-in page and the window say so
	    (docs/architecture/safeguards/automated-attacks.md#https). */
	plain_http: boolean;
}

export const account = $state<
	AccountState & {
		/** `loading` until the engine first answers, `unreachable` while it doesn't. */
		status: 'loading' | 'unreachable' | 'ready';
		/** The locked bar put off until the next start (Later). */
		later: boolean;
		/** The plain HTTP bar put off until the page loads again (Later). */
		http_later: boolean;
		/** Whether the first-start notice was answered, here or in another browser: until it is,
		    it shows before anything else (docs/architecture/safeguards/image-safety-check.md#the-notice). */
		notice_understood: boolean;
	}
>({
	status: 'loading',
	setup: false,
	authenticator_removed: false,
	signed_in: false,
	username: null,
	locked: false,
	untrusted_proxy: null,
	authentication: true,
	key_file: false,
	confirm_with_code: false,
	start: '',
	later: false,
	plain_http: false,
	http_later: false,
	notice_understood: false
});

/** Whether the first-start notice shows: before setup and the window. Once the account is set up
    it's answered only signed in, so a browser signed out signs in first. */
export const needsNotice = () => account.status === 'ready' && !account.notice_understood && !needsSignIn();

/** Whether the setup page shows: sign-in on and no account, or one whose authenticator was
    removed (docs/architecture/sign-in/account.md#recovery). */
export const needsSetup = () => account.status === 'ready' && account.authentication && account.setup;

/** Whether the sign-in page shows. */
export const needsSignIn = () => account.status === 'ready' && account.authentication && !account.setup && !account.signed_in;

let retry = 0;
let again: ReturnType<typeof setTimeout> | null = null;

/** The account's state from the engine, tried again while it can't be reached, one try waiting
    at a time however many asked. */
export async function loadAccount(): Promise<void> {
	try {
		const [state, notice] = await Promise.all([
			engineCallOrThrow<AccountState>('GET', '/api/account'),
			engineCallOrThrow<{ understood: string | null }>('GET', '/api/notice')
		]);
		const later = account.later && state.start === account.start;
		// The engine says whether they're locked only signed in.
		const locked = Boolean(state.locked);
		Object.assign(account, state, { locked, status: 'ready', later, notice_understood: !!notice.understood });
		retry = 0;
	} catch {
		if (account.status !== 'ready') account.status = 'unreachable';
		if (again) return;
		retry = Math.min(retry + 1, 5);
		again = setTimeout(() => {
			again = null;
			loadAccount();
		}, retry * 1000);
	}
}

/** The engine said this browser has no session (a 401, or the event socket's 4401): sign-in
    shows, or setup when `setup` says the account needs it. */
export function signedOut(setup = false): void {
	if (!account.authentication || account.status !== 'ready') return;
	if (account.signed_in) account.signed_in = false;
	// The page is sign-in's alone: a message still showing would tell what the window held.
	toasts.length = 0;
	if (setup) account.setup = true;
	// The socket's 4401 doesn't say whether setup is needed: a reset that removed the
	// authenticator ends every session too (docs/architecture/sign-in/account.md#recovery).
	void loadAccount();
}

setSignedOutHandler(signedOut);

/** Signed in, by setup or the sign-in page: the window follows the engine again. */
async function signedIn(): Promise<void> {
	await loadAccount();
	connectEvents();
}

// The pages show a refusal themselves.
const post = <T>(path: string, body: unknown) => engineCallOrThrow<T>('POST', path, body);

/** I Understand, on the first-start notice: the engine keeps when. */
export async function understandNotice(): Promise<void> {
	const done = await post<{ understood: string | null }>('/api/notice', {});
	account.notice_understood = !!done.understood;
}

// ── Setup (docs/architecture/sign-in/account.md#setup) ───────────────────────────────

export const checkSetupCode = (setup_code: string) => post<{ ok: boolean }>('/api/account/setup/code', { setup_code });

/** The username and password: the authenticator's `otpauth://` link and its key as text. */
export const beginSetup = (setup_code: string, username: string, password: string) =>
	post<{ link: string; key: string }>('/api/account/setup/authenticator', { setup_code, username, password });

/** The app's code confirms the authenticator: the recovery codes, and for a new account the
    recovery key, shown once. Signs this browser in. */
export async function finishSetup(setup_code: string, code: string): Promise<{ recovery_codes: string[]; recovery_key: string | null }> {
	const done = await post<{ recovery_codes: string[]; recovery_key: string | null; session_key?: string }>('/api/account/setup', { setup_code, code });
	if (done.session_key) keepSessionKey(done.session_key);
	return done;
}

/** Setup's last step was read: on to the window. */
export const setupDone = () => signedIn();

// ── Signing in and unlocking ─────────────────────────────────────────────────

/** The username, password and a code from the authenticator or a recovery code: with a
    recovery code, how many are left. */
export async function signIn(username: string, password: string, code: string): Promise<{ recovery_codes_left: number | null }> {
	const done = await post<{ recovery_codes_left: number | null; session_key: string }>('/api/account/sign-in', { username, password, code });
	keepSessionKey(done.session_key);
	await signedIn();
	return done;
}

/** The password alone, for the secrets locked since the engine started: the form the locked bar
    and Preferences › Account show, its field, its error and whether it's under way. */
export class Unlocking {
	password = $state('');
	error = $state('');
	busy = $state(false);

	submit = async (e: SubmitEvent): Promise<void> => {
		e.preventDefault();
		if (this.busy || !this.password) return;
		this.busy = true;
		this.error = '';
		try {
			const done = await post<{ locked: boolean }>('/api/account/unlock', { password: this.password });
			account.locked = done.locked;
		} catch (err) {
			this.error = message(err);
		} finally {
			this.password = '';
			this.busy = false;
		}
	};
}

// ── Preferences › Account (docs/architecture/sign-in/account.md#recovery) ────────────
// Each change asks for the password and a code again: from the authenticator, or a recovery code.

/** `revoke_tokens`: the API tokens are revoked too, as after a session that was taken. The new
    password unlocks the secrets too, if they were locked. */
export async function changePassword(password: string, code: string, new_password: string, revoke_tokens = false): Promise<void> {
	const done = await post<{ ok: boolean; locked: boolean }>('/api/account/password', { password, code, new_password, revoke_tokens });
	account.locked = done.locked;
}

/** A new authenticator's link and key; the old one works until `confirmAuthenticator`. */
export const beginAuthenticator = (password: string, code: string) =>
	post<{ link: string; key: string }>('/api/account/authenticator', { password, code });

/** The new app's code makes it the authenticator: new recovery codes, shown once. */
export const confirmAuthenticator = (code: string) => post<{ recovery_codes: string[] }>('/api/account/authenticator/confirm', { code });

export const newRecoveryCodes = (password: string, code: string) =>
	post<{ recovery_codes: string[] }>('/api/account/recovery-codes', { password, code });

/** A new recovery key, shown once: the old one, a key file's too, no longer opens the secrets. */
export const newRecoveryKey = (password: string, code: string) => post<{ recovery_key: string }>('/api/account/recovery-key', { password, code });

/** This browser's session ends: the sign-in page shows in place of the window. Everywhere, every
    session ends, and with `revoke_tokens` the API tokens are revoked too, given the password and a
    code again. */
export async function signOut(everywhere = false, revoke_tokens = false, password = '', code = ''): Promise<void> {
	const body = everywhere ? (revoke_tokens ? { revoke_tokens, password, code } : {}) : {};
	await post(everywhere ? '/api/account/sign-out-everywhere' : '/api/account/sign-out', body);
	keepSessionKey(null);
	signedOut();
}

/** Every other browser's session ends, this one staying signed in, given the password and a code
    again; with `revoke_tokens` the API tokens are revoked too. */
export async function signOutOthers(password: string, code: string, revoke_tokens = false): Promise<void> {
	await post('/api/account/sign-out-everywhere', { revoke_tokens, keep_this: true, password, code });
}

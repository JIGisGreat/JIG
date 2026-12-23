/* The environment a scratch engine runs in: the browser suite's, perf's and `npm run
   scratch-engine`'s. Everything is under its own folder, its home too (`HOME` and the XDG
   folders), so `~`, the File Browser's own Places and anything else that finds the home folder
   find a scratch one, never the developer's. uv keeps the developer's cache, the database server
   is the repository's shared one, and nothing reaches a real Ollama server. `outsideScratch` is
   the check each makes before trusting the engine; `portInUse` the one before starting it,
   `scratchProcesses` starting and stopping it and removing its folder, `signUp` its account, and
   `engineCall` how they talk to it. */

import { spawn } from 'node:child_process';
import { createHmac, randomBytes } from 'node:crypto';
import { mkdirSync, readFileSync, rmSync } from 'node:fs';
import { createConnection } from 'node:net';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

/** The defaults the browser suite's and perf's engines seed (`JIG_DEFAULTS_DIR`), fixed, so
    the ones JIG ships can change without them (e2e/CLAUDE.md). */
export const TEST_DEFAULTS = fileURLToPath(new URL('../e2e/defaults', import.meta.url));

/** Where scratch engines and the engine's tests share JIG's own database server. */
const SURREALDB = fileURLToPath(new URL('../.surrealdb', import.meta.url));

/** The variables for an engine whose JIG_HOME is `home`. */
export function scratchEnv(home) {
	const own = join(home, 'home');
	const xdg = { XDG_CONFIG_HOME: '.config', XDG_DATA_HOME: '.local/share', XDG_CACHE_HOME: '.cache', XDG_STATE_HOME: '.local/state' };
	for (const [name, path] of Object.entries(xdg)) mkdirSync((xdg[name] = join(own, path)), { recursive: true });
	return {
		JIG_HOME: home,
		HOME: own,
		...xdg,
		UV_CACHE_DIR: process.env.UV_CACHE_DIR ?? join(homedir(), '.cache', 'uv'),
		OLLAMA_HOST: 'http://127.0.0.1:9',
		// The engine refuses to remove the home folder, as it does in development.
		JIG_PROTECT_HOME: '1',
		// Never the machine's own Docker or Podman: its socket is root on the host
		// (docs/editors/containers/access.md#access).
		JIG_CONTAINERS: '0',
		// JIG's own database server, installed once in the repository's ignored .surrealdb/ and
		// shared with the engine's tests, rather than downloaded into every scratch home.
		JIG_SURREALDB_DIR: SURREALDB
	};
}

/** What an engine's `/api/health` names outside `home`: its paths and its home folder, and
    whether it leaves home unprotected. Empty for a scratch engine started with `scratchEnv(home)`. */
export function outsideScratch(health, home) {
	const inside = resolve(home) + '/';
	const outside = [...Object.values(health.paths ?? {}), health.home ?? '(no home reported)'].filter((p) => !resolve(p).startsWith(inside));
	return health.home_protected ? outside : [...outside, '(home not protected)'];
}

/** Whether something answers on this port of 127.0.0.1. */
export function portInUse(port) {
	return new Promise((ok) => {
		const s = createConnection({ port: Number(port), host: '127.0.0.1' }, () => (s.destroy(), ok(true)));
		s.on('error', () => ok(false));
	});
}

/** The programs a scratch engine's script starts (the engine, an editor), whose folder is `home`:
    `start` runs one in a process group of its own, so stopping it stops what it started, its
    standard error's end kept as `log`; `stop` ends them all, waits for each to exit, and only then
    removes `home`. Ctrl+C stops them too. */
export function scratchProcesses(home) {
	const children = [];
	let stopping = false;
	const start = (command, args, env, { shell = false } = {}) => {
		const child = spawn(command, args, { shell, detached: true, stdio: ['ignore', 'ignore', 'pipe'], env: { ...process.env, ...env } });
		child.log = '';
		child.stderr.on('data', (d) => (child.log = (child.log + d).slice(-4000)));
		child.exited = new Promise((done) =>
			child.on('exit', (code) => {
				if (code && !stopping) console.error(`${[command, ...args].join(' ')} stopped (${code}):\n${child.log}`);
				done();
			})
		);
		children.push(child);
		return child;
	};
	const signal = (name) => {
		for (const c of children) {
			try {
				process.kill(-c.pid, name);
			} catch {
				// Already gone.
			}
		}
	};
	let stopped;
	const stop = () =>
		(stopped ??= (async () => {
			stopping = true;
			signal('SIGTERM');
			// One that won't stop is killed, so the folder isn't removed under it.
			const kill = setTimeout(() => signal('SIGKILL'), 15_000);
			await Promise.all(children.map((c) => c.exited));
			clearTimeout(kill);
			rmSync(home, { recursive: true, force: true });
		})());
	process.on('SIGINT', () => stop().finally(() => process.exit(130)));
	return { start, stop };
}

// The token `signUp` made, by engine.
const tokens = new Map();

/** The header that signs a request in to `engine`, once `signUp` has made its token. */
export function authorization(engine) {
	return tokens.has(engine) ? { authorization: `Bearer ${tokens.get(engine)}` } : {};
}

/** The authenticator's code for `seed` at `time` (RFC 6238), as `engine/jig/account/totp.py`. */
export function totp(seed, time = Date.now()) {
	const counter = Buffer.alloc(8);
	counter.writeBigUInt64BE(BigInt(Math.floor(time / 30_000)));
	const mac = createHmac('sha1', seed).update(counter).digest();
	const at = mac[mac.length - 1] & 0xf;
	return String((mac.readUInt32BE(at) & 0x7fffffff) % 1_000_000).padStart(6, '0');
}

function base32(text) {
	const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
	let bits = '';
	for (const c of text.replace(/=+$/, '').toUpperCase()) bits += alphabet.indexOf(c).toString(2).padStart(5, '0');
	return Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
}

/** Set up the account of the scratch engine at `engine`, whose JIG_HOME is `home`, as the
    editor's setup does: the setup code from its log in `home`, a throwaway username and
    password, and the authenticator's code worked out here. Then an API token, which
    `engineCall` and `authorization` send it from then on. Gives the account (its recovery codes
    too), the session's cookie and its page's key (`sessionKey`, sent as `X-JIG-Session` beside
    the cookie), and the token; nothing is kept outside `home`. */
export async function signUp(engine, home) {
	const sleep = () => new Promise((r) => setTimeout(r, 200));
	for (const end = Date.now() + 120_000; !(await fetch(engine + '/api/health').catch(() => null))?.ok; await sleep()) {
		if (Date.now() > end) throw new Error(`${engine} didn't answer`);
	}
	let code;
	for (const end = Date.now() + 30_000; !code; await sleep()) {
		if (Date.now() > end) throw new Error(`No setup code in ${home}/logs/jig.log`);
		try {
			code = readFileSync(join(home, 'logs', 'jig.log'), 'utf8').match(/setup code is [0-9A-Z]{5}-[0-9A-Z]{5}/g)?.at(-1)?.slice(-11);
		} catch {
			// Not written yet.
		}
	}
	const post = async (path, body, headers = {}) => {
		const res = await fetch(engine + path, { method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body) });
		if (!res.ok) throw new Error(`POST ${path}: ${res.status} ${await res.text()}`);
		return res;
	};
	// The first-start notice, answered as a person would before setup, so the page opens on setup
	// or the window (docs/architecture/safeguards/image-safety-check.md#the-notice).
	// It's answered only with the editor's client header, as the editor sends it.
	await post('/api/notice', {}, { 'x-jig-client': 'scratch-env' });
	const username = 'scratch';
	const password = randomBytes(12).toString('base64url');
	const begun = await (await post('/api/account/setup/authenticator', { setup_code: code, username, password })).json();
	const seed = base32(new URL(begun.link).searchParams.get('secret'));
	const done = await post('/api/account/setup', { setup_code: code, code: totp(seed) });
	// The session is setup's cookie and its page's key together (docs/architecture/sign-in/sessions.md#sessions).
	const { recovery_codes, session_key: sessionKey } = await done.clone().json();
	const session = done.headers.getSetCookie().find((c) => c.startsWith('jig_session_'));
	if (!session) throw new Error('setup gave no session cookie');
	const [name, value] = session.split(';')[0].split('=');
	const cookie = { name, value };
	// Making a token asks for the password and a code again: the next step's, as setup used this one's.
	const again = { name: 'Scratch', password, code: totp(seed, Date.now() + 30_000) };
	const made = await (await post('/api/account/tokens', again, { cookie: `${name}=${value}`, 'x-jig-session': sessionKey })).json();
	tokens.set(engine, made.token);
	return { username, password, key: begun.key, seed, recovery_codes, cookie, sessionKey, token: made.token };
}

/** A request to the engine at `engine`, signed in once `signUp` has run; the answer's JSON. */
export async function engineCall(engine, method, path, body) {
	const res = await fetch(engine + path, {
		method,
		headers: { 'content-type': 'application/json', ...authorization(engine) },
		body: body === undefined ? undefined : JSON.stringify(body)
	});
	if (!res.ok) throw new Error(`${method} ${path}: ${res.status} ${await res.text()}`);
	const text = await res.text();
	return text ? JSON.parse(text) : null;
}

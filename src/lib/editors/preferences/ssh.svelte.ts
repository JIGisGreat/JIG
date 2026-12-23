/* Preferences › Connections › SSH Keys (docs/architecture/ssh-keys/README.md): the keys JIG keeps
   and its agent's state, the known hosts and the host nicknames. The requests are the engine's
   endpoints (`api/ssh.py`), thrown for the caller to show; a private half is never here, since no
   endpoint gives one. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { engineCallOrThrow as call, onDataChange } from '#lib/app/engine.svelte.ts';
import { engineText, message, type EngineMessage } from '#lib/app/errors.ts';
import { reconcile } from '#lib/utils/reconcile.ts';

export interface SshKey {
	id: string;
	name: string;
	type: 'ed25519' | 'rsa' | 'ecdsa' | string;
	bits: number;
	fingerprint: string;
	comment: string;
	/** UTC, ISO 8601. */
	created: string;
	hosts: string[];
	rotate_after: number | null;
	/** `active`, or `replaced`: kept after Rotate, and still lent, until it's deleted. */
	state: 'active' | 'replaced' | string;
	/** The key Rotate made in its place, once it's replaced. */
	replaced_by: string;
	/** When it's due to be rotated (UTC, ISO 8601), and whether that's come. */
	due_at: string | null;
	due: boolean;
	/** Its `authorized_keys` line, with the comment. */
	public_key: string;
	locked: boolean;
}

export interface SshAgent {
	running: boolean;
	/** The keys it lends, by id. */
	lent: string[];
	why: string | null;
	why_said: EngineMessage | null;
}

export interface KnownHost {
	/** Its name and fingerprint, unique in the list: the editor's, not the engine's. */
	id: string;
	host: string;
	port: number;
	/** As known_hosts writes it: `[host]:port` for a port other than 22. */
	name: string;
	type: string;
	fingerprint: string;
	key: string;
	added: string;
}

export interface HostNickname {
	/** What to type after ssh. */
	nickname: string;
	host: string;
	port: number;
	/** As known_hosts writes the host. */
	name: string;
	/** Empty for ssh's own. */
	user: string;
	/** `user@host`, as people write it. */
	target: string;
	added: string;
	/** Whether its host is still a known host. */
	known: boolean;
}

export interface ScannedKey {
	type: string;
	fingerprint: string;
	status: 'new' | 'kept' | 'changed';
	/** The fingerprint kept for its type, when there is one. */
	kept_fingerprint: string;
}

export interface Scan {
	host: string;
	port: number;
	name: string;
	keys: ScannedKey[];
	known: boolean;
	changed: boolean;
}

export const ssh = $state<{ keys: SshKey[]; agent: SshAgent | null; hosts: KnownHost[]; nicknames: HostNickname[]; loaded: boolean; hosts_loaded: boolean; nicknames_loaded: boolean; error: string | null }>({
	keys: [],
	agent: null,
	hosts: [],
	nicknames: [],
	loaded: false,
	hosts_loaded: false,
	nicknames_loaded: false,
	error: null
});

// Read again, only what changed is changed (`reconcile`, objects matched by id), so a list of
// hundreds isn't drawn again for one change, or for none.
const update = <T>(into: T, from: T): T => reconcile(into, from) as T;

export async function loadSshKeys(): Promise<void> {
	try {
		const body = await call<{ keys: SshKey[]; agent: SshAgent }>('GET', '/api/ssh/keys');
		ssh.keys = update(ssh.keys, body.keys);
		ssh.agent = update(ssh.agent, body.agent);
		ssh.error = null;
	} catch (e) {
		ssh.error = message(e);
	} finally {
		ssh.loaded = true;
	}
}

export async function loadKnownHosts(): Promise<void> {
	try {
		const hosts = (await call<{ hosts: Omit<KnownHost, 'id'>[] }>('GET', '/api/ssh/hosts')).hosts;
		ssh.hosts = update(ssh.hosts, hosts.map((h) => ({ ...h, id: `${h.name} ${h.fingerprint}` })));
		ssh.hosts_loaded = true;
	} catch (e) {
		ssh.error = message(e);
	}
}

export async function loadNicknames(): Promise<void> {
	try {
		const found = (await call<{ nicknames: HostNickname[] }>('GET', '/api/ssh/nicknames')).nicknames;
		ssh.nicknames = update(ssh.nicknames, found);
		ssh.nicknames_loaded = true;
	} catch (e) {
		ssh.error = message(e);
	}
}

/** A nickname for a known host: `new` is false when it was there already. */
export async function addNickname(nickname: string, host: string, port: number, user: string): Promise<HostNickname & { new: boolean }> {
	const done = await call<HostNickname & { new: boolean }>('POST', '/api/ssh/nicknames', { nickname, host, port, user });
	await loadNicknames();
	return done;
}

export async function removeNickname(nickname: string): Promise<void> {
	await call('DELETE', `/api/ssh/nicknames/${encodeURIComponent(nickname)}`);
	ssh.nicknames = ssh.nicknames.filter((n) => n.nickname !== nickname);
}

export interface NewKey {
	name: string;
	type: string;
	comment: string;
	hosts: string[];
}

export interface ImportedKey {
	text: string;
	path: string;
	passphrase: string;
	name: string;
	comment: string;
	hosts: string[];
}

const keyUrl = (id: string) => `/api/ssh/keys/${encodeURIComponent(id)}`;

function put(k: SshKey): void {
	const i = ssh.keys.findIndex((x) => x.id === k.id);
	ssh.keys = i < 0 ? [...ssh.keys, k] : ssh.keys.map((x) => (x.id === k.id ? k : x));
}

/** A key made, or imported: the agent's state is read again, since it may have started. */
async function kept(k: SshKey): Promise<SshKey> {
	put(k);
	void loadSshKeys();
	return k;
}

export const makeKey = async (key: NewKey) => kept(await call<SshKey>('POST', '/api/ssh/keys', key));

export const importKey = async (key: ImportedKey) => kept(await call<SshKey>('POST', '/api/ssh/keys/import', key));

export type KeyChanges = Partial<Pick<SshKey, 'name' | 'comment' | 'hosts' | 'rotate_after'>>;

export async function editKey(id: string, changes: KeyChanges): Promise<void> {
	put(await call<SshKey>('PATCH', keyUrl(id), changes));
}

export async function deleteKey(id: string): Promise<void> {
	await call('DELETE', keyUrl(id));
	ssh.keys = ssh.keys.filter((k) => k.id !== id);
	void loadSshKeys();
}

/** A new key in place of `id`, which is kept as replaced: both are read again. */
export async function rotateKey(id: string): Promise<{ key: SshKey; replaced: SshKey }> {
	const done = await call<{ key: SshKey; replaced: SshKey }>('POST', `${keyUrl(id)}/rotate`);
	put(done.replaced);
	put(done.key);
	void loadSshKeys();
	return done;
}

/** A host's `authorized_keys` to change, and the key to sign in with: empty for any key lent. */
export interface OnHost {
	host: string;
	port: number;
	user: string;
	sign_with: string;
}

/** A key's public half added to a host's `authorized_keys`; `added` is false when it was there. */
export const installKey = (id: string, on: OnHost) => call<{ host: string; added: boolean }>('POST', `${keyUrl(id)}/install`, on);

/** A key's public half taken out of a host's `authorized_keys`; `removed` is false when it wasn't there. */
export const uninstallKey = (id: string, on: OnHost) => call<{ host: string; removed: boolean }>('POST', `${keyUrl(id)}/uninstall`, on);

export const scanHost = (host: string, port: number) => call<Scan>('POST', '/api/ssh/hosts/scan', { host, port });

export async function addHost(host: string, port: number, fingerprints: string[]): Promise<number> {
	const done = await call<{ added: KnownHost[] }>('POST', '/api/ssh/hosts', { host, port, fingerprints });
	await loadKnownHosts();
	return done.added.length;
}

/** known_hosts lines trusted: how many keys were added (those kept already aren't). */
export async function importHosts(text: string): Promise<number> {
	const done = await call<{ added: KnownHost[] }>('POST', '/api/ssh/hosts/import', { text });
	await loadKnownHosts();
	return done.added.length;
}

/** All of a host's keys, or the one with `fingerprint`. */
export async function removeHost(host: string, port: number, fingerprint = ''): Promise<void> {
	const query = new URLSearchParams({ port: String(port), ...(fingerprint ? { fingerprint } : {}) });
	await call('DELETE', `/api/ssh/hosts/${encodeURIComponent(host)}?${query}`);
	ssh.hosts = ssh.hosts.filter((h) => !(h.host === host && h.port === port && (!fingerprint || h.fingerprint === fingerprint)));
}

/** A key's type as people write it: Ed25519, RSA 4096. */
export function keyType(k: Pick<SshKey, 'type' | 'bits'>): string {
	if (k.type === 'ed25519') return 'Ed25519';
	return `${k.type.toUpperCase()} ${k.bits}`;
}

/** A host key's type as people write it: ssh-ed25519 is Ed25519, ecdsa-sha2-nistp256 ECDSA P-256. */
export function hostKeyType(type: string): string {
	if (type === 'ssh-ed25519') return 'Ed25519';
	if (type === 'ssh-rsa') return 'RSA';
	const curve = /^ecdsa-sha2-nistp(\d+)$/.exec(type);
	if (curve) return `ECDSA P-${curve[1]}`;
	if (type.startsWith('sk-')) return t('Security key ({type})', { type: type.includes('ed25519') ? 'Ed25519' : 'ECDSA' });
	return type;
}

/** A fingerprint short enough for a line: its first characters after `SHA256:`. */
export const shortFingerprint = (fp: string) => `${fp.replace(/^SHA256:/, '').slice(0, 12)}…`;

/** Why the agent lends no keys, in the language shown; empty when it can. */
export const agentWhy = (a: SshAgent | null) => (a?.why ? engineText(a.why, a.why_said, t.engine) : '');

// Changed by a node, an agent or another tab: read again if shown.
onDataChange((c) => {
	if (ssh.loaded && ['ssh_keys', '*'].includes(c.what)) void loadSshKeys();
	if (ssh.hosts_loaded && ['known_hosts', '*'].includes(c.what)) void loadKnownHosts();
	// A nickname's host known or not changes with the known hosts.
	if (ssh.nicknames_loaded && ['host_nicknames', 'known_hosts', '*'].includes(c.what)) void loadNicknames();
});

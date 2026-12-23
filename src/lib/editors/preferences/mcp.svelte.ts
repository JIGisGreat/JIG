/* MCP servers (docs/ai/mcp/servers.md#servers), as Preferences › Connections › MCP shows and edits them. A variable a
   server names (`${GITHUB_TOKEN}`) is only named here, with whether it's set; its value is set as
   that environment variable and filled in by the engine as the server starts. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { engineText, failure, message } from '#lib/app/errors.ts';
import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';

export interface McpServer {
	id: string;
	name: string;
	/** `stdio`, a command run on the engine's machine, or `http`, a Streamable HTTP address. */
	transport: string;
	command: string;
	args: string[];
	env: Record<string, string>;
	url: string;
	headers: Record<string, string>;
	/** The tools the user has said change nothing. */
	read_only: string[];
	/** Its tools' results don't count as read from outside JIG: the user's alone to set, here
	    (docs/architecture/safeguards/untrusted-content.md#trusted-mcp-servers). */
	trusted: boolean;
	/** The user's own OAuth client, for a server that doesn't register JIG: its id, and its
	    secret as a variable, `${NAME}`. */
	client_id: string;
	client_secret: string;
	/** Signed in with OAuth (docs/ai/mcp/signing-in.md). */
	signed_in: boolean;
	/** Its transport's name. */
	label: string;
	/** The variables it names, and whether each is set. */
	variables: { name: string; set: boolean }[];
	/** What it still needs. */
	status: 'no_command' | 'no_address' | 'no_variables' | 'needs_sign_in' | null;
}

export interface McpTool {
	name: string;
	title: string;
	description: string;
	read_only: boolean;
	/** What its server says of it: shown, never trusted. */
	hints: { read_only: boolean | null; destructive: boolean | null; idempotent: boolean | null; open_world: boolean | null };
}

export interface McpTest {
	ok: boolean;
	message: string;
	tools: McpTool[];
}

export type McpChanges = Partial<Pick<McpServer, 'name' | 'transport' | 'command' | 'args' | 'env' | 'url' | 'headers' | 'read_only' | 'client_id' | 'client_secret'>>;

export const mcp = $state<{ list: McpServer[]; transports: { transport: string; label: string }[]; loaded: boolean; error: string | null }>({
	list: [],
	transports: [],
	loaded: false,
	error: null
});

export async function loadServers(): Promise<void> {
	try {
		const res = await fetch('/api/mcp/servers');
		if (!res.ok) throw new Error(`engine responded ${res.status}`);
		const body = await res.json();
		mcp.list = body.servers;
		mcp.transports = body.transports;
		mcp.error = null;
	} catch (e) {
		mcp.error = message(e);
	} finally {
		mcp.loaded = true;
	}
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T | null> {
	try {
		const res = await fetch(path, {
			method,
			headers: body ? { 'content-type': 'application/json', ...clientHeaders } : clientHeaders,
			...(body ? { body: JSON.stringify(body) } : {})
		});
		if (!res.ok) throw new Error((await failure(res)).message);
		return await res.json();
	} catch (e) {
		report('error', rpt("Couldn't change the MCP server: {error}", { error: message(e) }));
		return null;
	}
}

function put(s: McpServer): void {
	const i = mcp.list.findIndex((x) => x.id === s.id);
	mcp.list = i < 0 ? [...mcp.list, s] : mcp.list.map((x) => (x.id === s.id ? s : x));
}

const url = (id: string) => `/api/mcp/servers/${encodeURIComponent(id)}`;

export async function addServer(transport: string): Promise<McpServer | null> {
	const made = await send<McpServer>('POST', '/api/mcp/servers', { transport, name: t('MCP Server') });
	if (made) put(made);
	return made;
}

export async function changeServer(id: string, changes: McpChanges): Promise<McpServer | null> {
	const now = await send<McpServer>('PATCH', url(id), changes);
	if (now) put(now);
	return now;
}

/** Trusted, switched by the user: never an undo step, as trusting a signer isn't. */
export async function trustServer(id: string, trusted: boolean): Promise<McpServer | null> {
	const now = await send<McpServer>('PUT', `${url(id)}/trusted`, { trusted, confirm: true });
	if (now) put(now);
	return now;
}

export async function removeServer(id: string): Promise<void> {
	if (await send('DELETE', url(id))) mcp.list = mcp.list.filter((s) => s.id !== id);
}

/** Whether it starts or answers, and its tools, or what went wrong. */
export async function testServer(id: string): Promise<McpTest> {
	try {
		const res = await fetch(`${url(id)}/test`, { method: 'POST', headers: clientHeaders });
		const body = await res.json().catch(() => null);
		if (res.ok) return { ...body, message: engineText(body.message, body.said, t.engine) };
		return { ok: false, tools: [], message: (await failure(res, body)).message };
	} catch (e) {
		return { ok: false, tools: [], message: message(e) };
	}
}

/** Where the server sends the browser back to: this window's address, which a client of the
    user's own must have among its redirects. */
export const callback = () => `${location.origin}/api/mcp/oauth/callback`;

/** Opens the server's sign-in page in a new tab, opened first while the click still counts so a
    pop-up blocker lets it through; the server is signed in once the user agrees there. A server
    that lets JIG in without signing in says so instead. */
export async function signIn(id: string): Promise<void> {
	const tab = window.open('', '_blank');
	const got = await send<{ url: string | null; message?: string; said?: Parameters<typeof engineText>[1] }>('POST', `${url(id)}/sign-in`, { address: location.origin });
	if (!got?.url) {
		tab?.close();
		if (got?.message) report('info', engineText(got.message, got.said, t.engine), {}, 4000);
		return;
	}
	if (!tab) {
		location.assign(got.url);
		return;
	}
	tab.opener = null;
	tab.location.href = got.url;
}

export async function signOut(id: string): Promise<void> {
	const now = await send<McpServer>('POST', `${url(id)}/sign-out`);
	if (now) put(now);
}

/** Lines of `NAME=value` (or `Name: value` for headers) as an object, and back. */
export function pairs(text: string, sep: '=' | ':'): Record<string, string> {
	const out: Record<string, string> = {};
	for (const line of text.split('\n')) {
		const at = line.indexOf(sep);
		if (!line.trim()) continue;
		if (at < 0) out[line.trim()] = '';
		else out[line.slice(0, at).trim()] = line.slice(at + 1).trim();
	}
	return out;
}

export const lines = (o: Record<string, string>, sep: '=' | ':') =>
	Object.entries(o).map(([k, v]) => (sep === '=' ? `${k}=${v}` : `${k}: ${v}`)).join('\n');

// Changed by a workflow or another window, or a variable set: read them again.
onDataChange((c) => {
	if (['mcp_servers', 'environment', '*'].includes(c.what) && mcp.loaded) void loadServers();
});

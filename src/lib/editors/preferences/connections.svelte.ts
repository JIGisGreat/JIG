/* Connections to the services models run on (docs/ai/models/connections.md), as Preferences › AI ›
   Model Providers shows and edits them. A key's value is never here: only its variable's name and whether it's
   set; the value is set as that environment variable. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { engineText, failure, message } from '#lib/app/errors.ts';
import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';

export interface Connection {
	id: string;
	name: string;
	kind: string;
	/** As saved: empty for the kind's own address. */
	url: string;
	/** The environment variable holding its key; empty for none. */
	key: string;
	/** As saved: null to tell from the address. */
	local: boolean | null;
	/** The kind's name. */
	label: string;
	/** The address it comes to. */
	address: string;
	on_this_machine: boolean;
	key_set: boolean;
}

export interface ConnectionKind {
	kind: string;
	label: string;
	/** What an empty address means. */
	address: string;
	/** What to say of the address, such as an example; empty for nothing more. */
	hint: string;
	/** A new connection's key variable. */
	key: string;
	/** Whether its models run on a machine it manages (loading and unloading mean something). */
	manages: boolean;
	/** Whether Add Connection offers it: JIG's own is always there, once. */
	addable: boolean;
}

export const connections = $state<{ list: Connection[]; kinds: ConnectionKind[]; loaded: boolean; error: string | null }>({
	list: [],
	kinds: [],
	loaded: false,
	error: null
});

export async function loadConnections(): Promise<void> {
	try {
		const res = await fetch('/api/connections');
		if (!res.ok) throw new Error(`engine responded ${res.status}`);
		const body = await res.json();
		connections.list = body.connections;
		connections.kinds = body.kinds;
		connections.error = null;
	} catch (e) {
		connections.error = e instanceof Error ? e.message : String(e);
	} finally {
		connections.loaded = true;
	}
}

async function send(method: string, path: string, body?: unknown): Promise<Connection | null> {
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
		report('error', rpt("Couldn't change the connection: {error}", { error: message(e) }));
		return null;
	}
}

function put(c: Connection): void {
	const i = connections.list.findIndex((x) => x.id === c.id);
	connections.list = i < 0 ? [...connections.list, c] : connections.list.map((x) => (x.id === c.id ? c : x));
}

const url = (id: string) => `/api/connections/${encodeURIComponent(id)}`;

export async function addConnection(kind: string): Promise<Connection | null> {
	const made = await send('POST', '/api/connections', { kind });
	if (made) put(made);
	return made;
}

export async function changeConnection(id: string, changes: Partial<Pick<Connection, 'name' | 'url' | 'key' | 'local'>>): Promise<void> {
	const now = await send('PATCH', url(id), changes);
	if (now) put(now);
}

export async function removeConnection(id: string): Promise<void> {
	if (await send('DELETE', url(id))) connections.list = connections.list.filter((c) => c.id !== id);
}

/** Whether it answers, and what it said or what went wrong. */
export async function testConnection(id: string): Promise<{ ok: boolean; message: string }> {
	try {
		const res = await fetch(`${url(id)}/test`, { method: 'POST', headers: clientHeaders });
		const body = await res.json().catch(() => null);
		// What it said or what went wrong, translated from the engine's message.
		if (res.ok) return { ok: body.ok, message: engineText(body.message, body.said, t.engine) };
		return { ok: false, message: (await failure(res, body)).message };
	} catch (e) {
		return { ok: false, message: message(e) };
	}
}

// Changed by a workflow or another tab, or a key's variable set: read them again if shown.
onDataChange((c) => {
	if (['connections', 'environment', '*'].includes(c.what) && connections.loaded) void loadConnections();
});

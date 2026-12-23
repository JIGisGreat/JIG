/* JIG as an MCP server (docs/ai/mcp/jig-as-a-server.md), as Preferences › Connections › MCP shows it: whether
   it's on, and what it offers, a `tools` value. Under the account's paths, which a token can't
   change. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { failure, message } from '#lib/app/errors.ts';
import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';
import type { ToolEntry } from '#lib/editors/chat/agents.svelte.ts';

const PATH = '/api/account/mcp-server';

export const offer = $state<{ on: boolean; tools: ToolEntry[]; path: string; loaded: boolean }>({
	on: false,
	tools: [],
	path: '/mcp',
	loaded: false
});

function take(body: { on: boolean; tools: ToolEntry[]; path: string }): void {
	offer.on = body.on;
	offer.tools = body.tools;
	offer.path = body.path;
	offer.loaded = true;
}

export async function loadOffer(): Promise<void> {
	try {
		const res = await fetch(PATH);
		if (!res.ok) throw new Error((await failure(res)).message);
		take(await res.json());
	} catch (e) {
		report('error', rpt("Couldn't load JIG's MCP server: {error}", { error: message(e) }));
	}
}

export async function changeOffer(changes: { on?: boolean; tools?: ToolEntry[] }): Promise<void> {
	try {
		const res = await fetch(PATH, {
			method: 'PATCH',
			headers: { 'content-type': 'application/json', ...clientHeaders },
			body: JSON.stringify(changes)
		});
		if (!res.ok) throw new Error((await failure(res)).message);
		take(await res.json());
	} catch (e) {
		report('error', rpt("Couldn't change JIG's MCP server: {error}", { error: message(e) }));
	}
}

/** The address a client reaches, as this window has JIG's. */
export const address = () => `${location.origin}${offer.path}`;

/** What to give Claude Code, and the JSON most other clients take, for a token. */
export function clientSettings(token: string): { command: string; json: string } {
	const header = `Authorization: Bearer ${token}`;
	const json = { mcpServers: { jig: { type: 'http', url: address(), headers: { Authorization: `Bearer ${token}` } } } };
	return {
		command: `claude mcp add --transport http jig ${address()} --header "${header}"`,
		json: JSON.stringify(json, null, 2)
	};
}

onDataChange((c) => {
	if (['mcp_offer', '*'].includes(c.what) && offer.loaded) void loadOffer();
});

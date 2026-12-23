/* The tool picker's Add menus (docs/ai/tools/choosing-tools.md): node types and whole Add-menu
   categories, workflow assets, catalogues and agents, and MCP servers' tools, a whole server or
   one tool (docs/ai/mcp/agent-tools.md). Each item's id is `<kind>:<ref>`, the entry
   it adds. */

import type { PopupMenuItem } from '#lib/components/PopupMenu.svelte';
import { cataloguePath, library, libraryAssets } from '#lib/editors/assets/library.svelte.ts';
import { nodeIcon } from '#lib/graph/icons.ts';
import { described, registry } from '#lib/graph/registry.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { engineText, failure, message } from '#lib/app/errors.ts';
import type { McpServer, McpTool } from '#lib/editors/preferences/mcp.svelte.ts';
import { agents, type ToolInfo } from './agents.svelte.ts';

/** A category's entry: every node in it, the category's English name from the engine. */
export const every = (category: string) => t('Every {category} node', { category: t.node(category) });

/** A whole server's entry. */
export const everyTool = (server: string) => t('Every tool of {server}', { server });

const why = (info?: ToolInfo) => (info?.why ? engineText(info.why, info.why_said, t.engine) : undefined);

export function nodeMenu(infos: Map<string, ToolInfo>): PopupMenuItem[] {
	const cats = new Map<string, PopupMenuItem[]>();
	for (const n of registry.nodes) {
		if (n.kind !== 'node' || n.legacy) continue;
		if (!cats.has(n.category)) cats.set(n.category, [{ id: `category:${n.category}`, label: every(n.category), icon: 'lucide:folder', description: tip('Every node in this category that a model can use, now and later') }]);
		const info = infos.get(n.id);
		cats.get(n.category)!.push({
			id: `node:${n.id}`,
			label: t.node(n.label, undefined, n.label_context),
			keywords: n.label,
			icon: nodeIcon(n),
			disabled: info ? !info.available : false,
			hint: info && !info.available ? t('can’t be a tool') : n.side_effects ? t('changes things') : undefined,
			description: why(info) ?? described(n.description),
			separator: cats.get(n.category)!.length === 1
		});
	}
	return [...cats].map(([c, children]) => ({ id: `cat:${c}`, label: t.node(c), children }));
}

export function workflowMenu(): PopupMenuItem[] {
	const assets = libraryAssets().filter((a) => a.saved);
	const byCat = new Map<string, PopupMenuItem[]>();
	for (const a of assets) {
		const path = cataloguePath(a.catalogue) ?? '';
		if (!byCat.has(path)) byCat.set(path, []);
		byCat.get(path)!.push({ id: `workflow:${a.key}`, label: a.name, icon: a.root ? 'lucide:workflow' : 'lucide:boxes', description: a.description || undefined });
	}
	const catalogues = [...library.catalogues].sort((x, y) => x.path.localeCompare(y.path));
	return [
		...[...byCat].sort(([x], [y]) => x.localeCompare(y)).map(([path, children]) => ({ id: `wcat:${path}`, label: path ? path.replaceAll('/', ' › ') : t('Unassigned'), children })),
		{
			id: 'catalogues',
			label: t('Whole Catalogues'),
			icon: 'lucide:library',
			separator: true,
			children: catalogues.map((c) => ({ id: `catalogue:${c.id}`, label: c.path.replaceAll('/', ' › '), description: tip('Every workflow asset in it and in the catalogues inside it, now and later') }))
		},
		{
			id: 'agents',
			label: t('Agents'),
			icon: 'lucide:bot',
			children: agents.list.filter((a) => a.asset).map((a) => ({ id: `agent:${a.key}`, label: a.name, icon: a.icon || 'lucide:bot', description: tip('Another agent: the model sends it a message and gets its reply') }))
		}
	];
}

/** A server's tools, or why it couldn't be reached. */
export type ServerTools = { server: McpServer; tools: McpTool[] | null; error?: string };

/** Every server's tools, side by side: a command's server is started, an address reached. */
export async function serverTools(servers: McpServer[]): Promise<ServerTools[]> {
	return Promise.all(servers.map(async (server): Promise<ServerTools> => {
		try {
			const res = await fetch(`/api/mcp/servers/${encodeURIComponent(server.id)}/tools`);
			if (!res.ok) return { server, tools: null, error: (await failure(res)).message };
			return { server, tools: (await res.json()).tools };
		} catch (e) {
			return { server, tools: null, error: message(e) };
		}
	}));
}

/** A submenu per server: every tool of it, then each tool; or, while they're being listed or
    when it couldn't be reached, a line saying so. */
export function mcpMenu(servers: McpServer[], listed: ServerTools[] | null): PopupMenuItem[] {
	return servers.map((s) => {
		const got = listed?.find((l) => l.server.id === s.id);
		const children: PopupMenuItem[] = !got
			? [{ id: `wait:${s.id}`, label: t('Listing its tools…'), disabled: true }]
			: got.tools === null
				? [{ id: `off:${s.id}`, label: t('Can’t be reached'), icon: 'lucide:circle-alert', disabled: true, description: got.error }]
				: [
					{ id: `mcp:${s.id}`, label: everyTool(s.name), icon: 'lucide:server', description: tip('Every tool of this server, now and as it adds them') },
					...got.tools.map((tool, i) => ({
						id: `mcp:${s.id}/${tool.name}`,
						label: tool.title || tool.name,
						keywords: tool.name,
						icon: 'lucide:plug',
						hint: tool.read_only ? undefined : t('changes things'),
						description: tool.description || undefined,
						separator: i === 0
					}))
				];
		return { id: `server:${s.id}`, label: s.name, icon: 'lucide:server', children };
	});
}

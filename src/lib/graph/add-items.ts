/* What the Add menu offers (Shift+A, and Add in the header): every node type in the engine's menu
   layout (`engine/jig/nodes/menu.py`, domains with headings in them), the workflow's groups under
   Utilities › Group, and assets by catalogue (docs/library/assets.md). As in Blender, a catalogue
   named like a menu adds to it ("AI/Agents" to AI › Agents); any other is a heading in the domain
   of the asset's kind, and assets in no catalogue are under its Unassigned; one named just like a
   domain is under that domain's Assets heading, or one of its own name where Assets is a heading
   of nodes (Resources). They're also listed in
   the menu the engine gives their kind (a departure, `PLACES` in `menu.py`): a prompt under
   Resources › Prompts, an agent or a behaviour under AI › Agents, a workflow under Utilities ›
   Group. */

import type { PopupMenuItem } from '#lib/components/PopupMenu.svelte';
import { cataloguePath, library, libraryAssets } from '#lib/editors/assets/library.svelte.ts';
import { agents } from '#lib/editors/chat/agents.svelte.ts';
import { assetLibraries } from '#lib/editors/assets/asset-libraries.svelte.ts';
import type { GraphEditor } from './editor.svelte.ts';
import { described, nodeDef, offered, placedAs, registry, searchWords } from './registry.svelte.ts';
import { quickAddItem } from './quick-add.ts';
import { commonBoost } from './add-boost.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { MenuEntry } from './types.ts';

/** The catalogue of assets in none, as their menu is found; shown translated. */
export const UNASSIGNED = 'Unassigned';
/** The heading of a domain's assets whose catalogue is the domain itself ("Utilities"). */
const OWN = 'Assets';
/** The ids of a submenu: the engine's, by its English path, and a catalogue's, by its name. */
const CATEGORY = 'category:';
const ASSETS = 'assets:';
const LIBRARY = 'library:';

/** An agent's Add menu id: the node the engine places an agent as, Send to Agent, with it picked
    (docs/ai/agents/chats.md#nodes). */
export const AGENT_PREFIX = 'agent:';

/** The engine's kinds of placed thing (`registry.places`) that are assets. */
type AssetKind = 'workflow' | 'behaviour' | 'prompt' | 'agent';

export interface AssetEntry {
	/** `asset:<key>`, or `agent:<key>` for an agent. */
	id: string;
	label: string;
	/** The asset's catalogue path, or Unassigned. */
	catalogue: string;
	description: string;
	/** From another workflow or a prompt, so added as a link; else one of this workflow's groups. */
	linked: boolean;
	icon: string;
	kind: AssetKind;
}

/** Assets that can go on the editor's canvas: saved ones (other workflows link the saved
    version) and this workflow's own, that wouldn't make a group contain itself; prompts,
    linked with their variables as sockets (docs/ai/prompts.md); and agents, as Send to
    Agent nodes. */
export function assetEntries(editor: GraphEditor): AssetEntry[] {
	if (editor.readonly) return [];
	const groups = libraryAssets()
		.filter((a) => (a.saved || a.workflow.id === editor.doc.workflowId) && editor.canAddAsset(a))
		.map((a): AssetEntry => {
			const linked = a.workflow.id !== editor.doc.workflowId;
			return {
				id: `asset:${a.key}`,
				label: a.name,
				catalogue: cataloguePath(a.catalogue) ?? UNASSIGNED,
				description: [a.description, linked ? tip('Linked from “{name}”', { name: a.workflow.name }) : tip('In this workflow')].filter(Boolean).join('\n'),
				linked,
				icon: linked ? 'lucide:link' : 'lucide:box',
				kind: a.usage === 'behaviour' ? 'behaviour' : 'workflow'
			};
		});
	const prompts = library.prompts.map(
		(p): AssetEntry => ({
			id: `asset:${p.key}`,
			label: p.name,
			catalogue: cataloguePath(p.catalogue) ?? UNASSIGNED,
			description: [p.description, tip('Prompt: its variables become sockets')].filter(Boolean).join('\n'),
			linked: true,
			icon: p.icon,
			kind: 'prompt'
		})
	);
	const people = placedAs('agent', {})
		? agents.list
				.filter((a) => a.asset)
				.map(
					(a): AssetEntry => ({
						id: `${AGENT_PREFIX}${a.key}`,
						label: a.name,
						catalogue: cataloguePath(a.catalogue) ?? UNASSIGNED,
						description: [a.description, tip('Agent: added as Send to Agent')].filter(Boolean).join('\n'),
						linked: false,
						icon: a.icon || 'lucide:bot',
						kind: 'agent'
					})
				)
		: [];
	return [...groups, ...prompts, ...people];
}

/** The engine's menu layout as menu items, with what this group can't have left out. */
function nodeMenus(editor: GraphEditor, entries: MenuEntry[], path: string): PopupMenuItem[] {
	const out: PopupMenuItem[] = [];
	let line = false;
	for (const e of entries) {
		if (e === null) {
			line = out.length > 0;
			continue;
		}
		let item: PopupMenuItem;
		if (typeof e === 'string') {
			const def = nodeDef(e);
			if (!def || def.kind === 'group' || !offered(editor, def)) continue;
			// A zone is listed by its Input, which places its Output with it.
			const label = def.zone ? t.node(def.zone) : editor.typeLabel(def);
			// Add to Quick Menu on its right-click, wherever the menu is drawn
			// (docs/editors/node-editor/editing.md#quick-menu).
			item = { id: e, label, description: described(def.description), keywords: searchWords(def, label), context: () => quickAddItem(e), ...commonBoost(path) };
		} else {
			const children = nodeMenus(editor, e.items, `${path}${e.label}/`);
			if (!children.length) continue;
			item = { id: `${CATEGORY}${path}${e.label}`, label: t.node(e.label), children };
		}
		out.push(line ? { ...item, separator: true } : item);
		line = false;
	}
	return out;
}

/** The menu, by path, the engine lists a kind's assets in when they're in no catalogue. */
function kindMenu(kind: AssetKind): string[] {
	return registry.places[kind]?.menu ?? [];
}

/** A submenu's name in English, as catalogues and the engine's places name it: the last of its
    path, which its id ends in. */
function englishName(item: PopupMenuItem): string | undefined {
	if (item.id.startsWith(ASSETS)) return item.id.slice(item.id.lastIndexOf('/') + 1).replace(/^assets:/, '');
	if (item.id.startsWith(LIBRARY)) return item.id;
	return item.id.startsWith(CATEGORY) ? item.id.slice(item.id.lastIndexOf('/') + 1).replace(/^category:/, '') : undefined;
}

/** The submenu at a path of English names, as deep as it goes, and how many names that took. */
function deepest(menus: PopupMenuItem[], path: string[]): { menu: PopupMenuItem | null; depth: number } {
	let menu: PopupMenuItem | null = null;
	let items = menus;
	let depth = 0;
	for (const label of path) {
		const next = items.find((i) => i.children && englishName(i) === label);
		if (!next) break;
		menu = next;
		items = next.children!;
		depth++;
	}
	return { menu, depth };
}

/** Item ids are node type ids, `group:<definition id>` for an existing group, `asset:<key>` for
    an asset, or `agent:<key>` for an agent. */
export function addItems(editor: GraphEditor): PopupMenuItem[] {
	const menus = nodeMenus(editor, registry.menu, '');

	// This workflow's groups, in the menu workflows are listed in.
	const groups = editor.insertableGroups().map((g, i): PopupMenuItem => ({ id: `group:${g.id}`, label: g.name, description: tip('Node group'), separator: i === 0 }));
	if (groups.length) {
		const path = kindMenu('workflow');
		const at = deepest(menus, path);
		if (at.menu && at.depth === path.length) at.menu.children = [...at.menu.children!, ...groups];
		else menus.push({ id: `${CATEGORY}Group`, label: t('Group'), children: groups.map((g) => ({ ...g, separator: false })) });
	}

	// Assets: in the menu their catalogue's path names, as deep as it matches; else in a heading of
	// the domain their kind is listed in, one per top-level catalogue, found there by name too
	// ("Agents" in AI › Agents), with what's in its sub-catalogues. Unassigned last.
	const unassigned = (a: AssetEntry) => Number(a.catalogue === UNASSIGNED);
	const assets = assetEntries(editor).sort((a, b) => unassigned(a) - unassigned(b) || a.catalogue.localeCompare(b.catalogue) || a.label.localeCompare(b.label));
	const added = new Set<PopupMenuItem>();
	const place = (menu: PopupMenuItem, a: AssetEntry, hint: string[]) => {
		// After a line in a node menu, where they join the nodes.
		const first = !added.has(menu);
		added.add(menu);
		menu.children = [...menu.children!, { id: a.id, label: a.label, hint: hint.join(' › ') || undefined, description: a.description, icon: a.icon, separator: first && menu.children!.length > 0 }];
	};
	const headed = new Set<PopupMenuItem>();
	const heading = (domain: PopupMenuItem, name: string): PopupMenuItem => {
		const label = name === UNASSIGNED ? t('Unassigned') : name === OWN ? t('Assets') : name;
		const made: PopupMenuItem = { id: `${ASSETS}${englishName(domain)}/${name}`, label, children: [], separator: !headed.has(domain) };
		headed.add(domain);
		domain.children = [...domain.children!, made];
		return made;
	};
	for (const a of assets) {
		const path = a.catalogue.split('/');
		const found = deepest(menus, path);
		let menu: PopupMenuItem;
		let depth = found.depth;
		if (found.menu && depth === 1 && path.length > 1) {
			// In a domain but no heading of it: the next level a heading, as the rest are.
			menu = heading(found.menu, path[1]);
			depth = 2;
		} else if (found.menu && depth === 1 && found.menu.id.startsWith(CATEGORY)) {
			// The domain itself: under a heading, as nothing in a domain is without one; never a
			// node heading named so (Resources › Assets), which gives it the catalogue's name.
			const domain = found.menu;
			const name = domain.children!.some((c) => c.id.startsWith(CATEGORY) && englishName(c) === OWN) ? path[0] : OWN;
			menu = domain.children!.find((c) => c.id === `${ASSETS}${englishName(domain)}/${name}`) ?? heading(domain, name);
		} else if (found.menu) menu = found.menu;
		else {
			const domain = deepest(menus, kindMenu(a.kind).slice(0, 1)).menu;
			const inside = domain ? deepest(domain.children!, path) : null;
			if (inside?.menu) ({ menu, depth } = { menu: inside.menu, depth: inside.depth });
			else if (domain) ({ menu, depth } = { menu: heading(domain, path[0]), depth: 1 });
			else {
				menu = { id: `${ASSETS}${path[0]}`, label: path[0] === UNASSIGNED ? t('Unassigned') : path[0], children: [] };
				menus.push(menu);
				depth = 1;
			}
		}
		place(menu, a, path.slice(depth));
		const kind = kindMenu(a.kind);
		if (a.catalogue === UNASSIGNED && kind.length) {
			const home = deepest(menus, kind);
			if (home.menu && home.depth === kind.length) place(home.menu, a, []);
		}
	}

	const assetMenus = menus.filter((m) => m.id.startsWith(ASSETS));
	const last = (m: PopupMenuItem) => Number(m.id === `${ASSETS}${UNASSIGNED}`);
	assetMenus.sort((a, b) => last(a) - last(b) || a.label.localeCompare(b.label));
	const nodes = menus.filter((m) => !assetMenus.includes(m));
	const all = [...nodes, ...assetMenus.map((m, i) => ({ ...m, separator: i === 0 })), ...libraryMenus(editor)];
	// One Output to a workflow, and one Group Output to a group: not offered while there is one.
	const held = new Set(editor.nodes.filter((n) => editor.kindOf(n) === 'group_output').map((n) => n.data.type));
	return mapLeaves(all, (leaf) => (held.has(leaf.id) ? { ...leaf, disabled: true } : leaf));
}

/** Each asset library's workflows and prompts, a menu each after this install's
    (docs/library/assets.md#asset-libraries): linked by their library keys. Kept apart, so
    Essentials' copies of the defaults aren't mixed with this install's own. */
function libraryMenus(editor: GraphEditor): PopupMenuItem[] {
	if (editor.readonly) return [];
	const out: PopupMenuItem[] = [];
	for (const lib of assetLibraries.list) {
		const items = assetLibraries.items
			.filter((i) => i.library === lib.id && (i.type === 'workflow' || i.type === 'prompt') && i.interface)
			.sort((a, b) => a.catalogue_path.localeCompare(b.catalogue_path) || a.name.localeCompare(b.name));
		if (!items.length) continue;
		out.push({
			id: `${LIBRARY}${lib.id}`,
			label: lib.builtin ? t('Essentials') : lib.name,
			icon: 'lucide:library',
			separator: !out.length,
			children: items.map((i) => ({
				id: `asset:${i.key}`,
				label: i.name,
				hint: i.catalogue_path.split('/').filter(Boolean).join(' › ') || undefined,
				description: [i.description, tip('Linked from the library “{name}”', { name: lib.name })].filter(Boolean).join('\n'),
				icon: i.type === 'prompt' ? 'lucide:message-square-quote' : 'lucide:link'
			}))
		});
	}
	return out;
}

/** A menu's items with each leaf replaced by `fn`'s item, or left out where it gives none; a
    submenu left empty goes too, and a line before what's left out moves to what follows. */
export function mapLeaves(items: PopupMenuItem[], fn: (leaf: PopupMenuItem) => PopupMenuItem | null): PopupMenuItem[] {
	const out: PopupMenuItem[] = [];
	let line = false;
	for (const item of items) {
		line ||= !!item.separator;
		const mapped = item.children ? { ...item, children: mapLeaves(item.children, fn) } : fn(item);
		if (!mapped || (mapped.children && !mapped.children.length)) continue;
		out.push({ ...mapped, separator: line && out.length > 0 });
		line = false;
	}
	return out;
}

/** The menu as flat sections for the toolbar, one per menu with items of its own, titled by its
    path ("Agents › Skills"), in the menu's order. `key` is the path in English, which the
    toolbar keeps a section folded by, as the title is translated. */
export function menuSections(items: PopupMenuItem[]): { key: string; title: string; entries: PopupMenuItem[] }[] {
	const out: { key: string; title: string; entries: PopupMenuItem[] }[] = [];
	const english = (m: PopupMenuItem) => englishName(m) ?? m.label;
	const stack: [PopupMenuItem, string, string][] = items.map((m): [PopupMenuItem, string, string] => [m, english(m), m.label]).reverse();
	while (stack.length) {
		const [menu, key, title] = stack.pop()!;
		const own = menu.children!.filter((c) => !c.children);
		if (own.length) out.push({ key, title, entries: own });
		const subs = menu.children!.filter((c) => c.children);
		for (const s of subs.reverse()) stack.push([s, `${key} › ${english(s)}`, `${title} › ${s.label}`]);
	}
	return out;
}

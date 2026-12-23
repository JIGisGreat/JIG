// What a data-block selector's browser lists, laid out as a mega menu (`DataBlockBrowser.svelte`,
// docs/editors/window/area-header.md#the-data-block-selector): its tabs Create, Recent, All, the
// kinds where there are several, lists of the editor's own (a chat's Pinned) and Assets, each but
// Recent and those lists grouped by catalogue, or by heading where nothing is catalogued; or, when
// it holds a few, one list without tabs. An item listed in several tabs keeps its id in each, so a
// search finds it once.

import type { PopupMenuItem } from './popup-menu.ts';

/** A browser's item, as MenuButton's: `onclick` shows it, `context` is its right-click. */
export interface BrowserItem extends PopupMenuItem {
	onclick?: () => void;
	children?: BrowserItem[];
	context?: () => BrowserItem[];
}

/** Something the browser can show, with what its details panel says of it. */
export interface BrowserEntry extends BrowserItem {
	/** Its kind's id, one of the browser's `kinds`. */
	kind?: string;
	/** Its catalogue's path ("Tools/Text"), null for Unassigned; left out where what's listed
	    isn't catalogued. */
	catalogue?: string | null;
	/** Where nothing listed is catalogued, the heading it's under, in the order first given:
	    Opened, Run Results; a chat's day. */
	group?: string;
	/** When it was last saved, as shown ("Today 08:00"): asked only for the details, as
	    formatting hundreds of dates would slow opening it. */
	saved?: () => string | undefined;
	/** Its picture's address, for the details panel while it's pointed at (an image): asked
	    only then, as the saved time is. */
	picture?: () => string | undefined;
}

/** A kind of what the browser lists: its tab's label (plural), its name (singular), its icon. */
export interface BrowserKind {
	id: string;
	label: string;
	name: string;
	icon: string;
}

/** A tab of the editor's own, its entries in their order (a chat's Pinned). */
export interface BrowserList {
	id: string;
	label: string;
	icon: string;
	entries: BrowserEntry[];
}

export interface BrowserMenu {
	/** What can be made: New Workflow, New Behaviour. */
	create: BrowserItem[];
	/** The last shown or saved, most recent first. */
	recent: BrowserEntry[];
	/** Everything, in the order shown. */
	all: BrowserEntry[];
	/** Its kinds, each a tab where two or more have something. */
	kinds?: BrowserKind[];
	/** Tabs of its own after Recent, each where it has something. */
	lists?: BrowserList[];
	/** Its assets, the editor can show (a workflow's groups among them). */
	assets?: BrowserEntry[];
	/** Said when there's nothing at all: "No open texts". */
	empty?: string;
	/** Told what's typed in its search, as it changes: a menu holding only some of what there is
	    (the newest chats) asks for what matches, and lists it as it lands. */
	search?: (query: string) => void;
	/** What that search found, by id in the order given, and for what: shown as it is, not
	    searched again by label, since it matched words the labels haven't (a chat's messages). */
	found?: { query: string; ids: string[] } | null;
}

/** A search's results in a browser: what its own search found for `query`, as given, once it has
    answered; until then, the leaves found by label. An item listed in several tabs is shown once. */
export function browserFound(leaves: PopupMenuItem[], query: string, found: BrowserMenu['found'], by_label: (leaves: PopupMenuItem[], query: string) => PopupMenuItem[]): PopupMenuItem[] {
	if (!found || found.query !== query.trim()) return by_label(leaves, query);
	const first = new Map<string, PopupMenuItem>();
	for (const l of leaves) if (!l.disabled && !first.has(l.id)) first.set(l.id, l);
	return found.ids.flatMap((id) => first.get(id) ?? []);
}

/** The tabs' names, in the language shown. */
export interface BrowserLabels {
	create: string;
	recent: string;
	all: string;
	assets: string;
	unassigned: string;
}

/** As many as one list holds: a browser with more has tabs. */
export const SHORT = 10;

/** A catalogue's path as a heading: "Tools › Text". */
export const catalogueHeading = (path: string): string => path.split('/').filter(Boolean).join(' › ');

/** Entries in a group per catalogue, by path, Unassigned last; untitled when none has one. Where
    none is catalogued, a group per heading (`group`) in the order first given. Each keeps its
    place in `entries` within its group. */
export function byCatalogue(entries: BrowserEntry[], key: string, unassigned: string): BrowserItem[] {
	if (!entries.length) return [];
	const catalogued = entries.some((e) => e.catalogue !== undefined);
	const groups = new Map<string, BrowserEntry[]>();
	for (const e of entries) {
		const path = (catalogued ? e.catalogue : e.group) ?? '';
		let list = groups.get(path);
		if (!list) groups.set(path, (list = []));
		list.push(e);
	}
	if (groups.size === 1 && groups.has('')) return [{ id: `${key}/`, label: '', children: entries }];
	if (!catalogued) return [...groups].map(([g, list]) => ({ id: `${key}/${g}`, label: g, children: list }));
	const paths = [...groups.keys()].sort((a, b) => Number(!a) - Number(!b) || a.localeCompare(b));
	return paths.map((p) => ({ id: `${key}/${p}`, label: p ? catalogueHeading(p) : unassigned, children: groups.get(p)! }));
}

/** The browser's menu as MegaMenu lays it out. A few things (`SHORT`) are one list: Create, then
    the catalogues (or headings), then the assets that aren't among them, or `empty`. More are
    tabs: Create (a tab that acts when it's one thing), Recent in its order, the editor's own
    lists, All, each kind where two or more have something, and Assets; a tab with nothing is left
    out. */
export function browserItems(menu: BrowserMenu, labels: BrowserLabels, heading: string): BrowserItem[] {
	const listed = new Set(menu.all.map((e) => e.id));
	const assets = menu.assets ?? [];
	const others = assets.filter((a) => !listed.has(a.id));
	if (menu.all.length + others.length <= SHORT) {
		return [{
			id: 'list',
			label: heading,
			children: [
				...(menu.create.length ? [{ id: 'create', label: labels.create, children: menu.create }] : []),
				...byCatalogue(menu.all, 'list', labels.unassigned),
				...(others.length ? [{ id: 'assets', label: labels.assets, children: others }] : []),
				...(!menu.all.length && !others.length && menu.empty ? [{ id: 'empty', label: '', children: [{ id: 'empty/', label: menu.empty, disabled: true }] }] : [])
			]
		}];
	}
	const [only] = menu.create;
	const create: BrowserItem[] = menu.create.length === 1
		? [{ ...only, id: 'create', label: labels.create, icon: 'lucide:plus', item_label: only.label }]
		: menu.create.length ? [{ id: 'create', label: labels.create, icon: 'lucide:plus', children: menu.create }] : [];
	const kinds = (menu.kinds ?? []).map((k) => ({ k, entries: menu.all.filter((e) => e.kind === k.id) })).filter((k) => k.entries.length);
	return [
		...create,
		...(menu.recent.length ? [{ id: 'recent', label: labels.recent, icon: 'lucide:history', children: [{ id: 'recent/', label: '', children: menu.recent }] }] : []),
		...(menu.lists ?? []).filter((l) => l.entries.length).map((l) => ({ id: `list:${l.id}`, label: l.label, icon: l.icon, children: [{ id: `list:${l.id}/`, label: '', children: l.entries }] })),
		{ id: 'all', label: labels.all, icon: 'lucide:list', children: byCatalogue(menu.all, 'all', labels.unassigned) },
		...(kinds.length > 1
			? kinds.map(({ k, entries }, i) => ({ id: `kind:${k.id}`, label: k.label, icon: k.icon, separator: i === 0, children: byCatalogue(entries, `kind:${k.id}`, labels.unassigned) }))
			: []),
		...(assets.length ? [{ id: 'assets', label: labels.assets, icon: 'lucide:library', separator: true, children: byCatalogue(assets, 'assets', labels.unassigned) }] : [])
	];
}

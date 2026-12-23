/* The Resource Manager's menus and keys: New (with the catalogue panel's buttons), Resource (and a
   right-click), View with its Columns, and the area's shortcuts, for one ResourceView. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { areaMenu } from '#lib/app/area-menu.ts';
import { addFont, makeItems, makes } from '#lib/app/add-menu.ts';
import { collectionItems, newCollection } from '#lib/app/collections.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { filtersItem, setView } from '#lib/app/interface.svelte.ts';
import { columnItems as listColumnItems, fitItem, sortItems } from '#lib/app/list-view.ts';
import { askShare, exportPrompt } from '#lib/app/exports.svelte.ts';
import { keptImageItems } from '#lib/graph/images.svelte.ts';
import { openInTextEditor } from '#lib/editors/files/files.svelte.ts';
import { homeDashboard, setHome } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { isWidget, showWidgetView } from '#lib/editors/layout/layouts.svelte.ts';
import { duplicateTheme } from '#lib/editors/theme/themes.svelte.ts';
import type { FontInfo } from '#lib/editors/theme/fonts.svelte.ts';
import { appendAsset } from './asset-libraries.svelte.ts';
import { assetItems, resourceTarget } from './asset-target.ts';
import { addCatalogue, naming } from './library.svelte.ts';
import { COLUMNS, refreshResources, type ResourceView } from './resource-view.svelte.ts';
import { deleteLabel, deleteWhyNot, type Resource } from './resources.svelte.ts';
import { canFile, catalogueItems, severalItems } from './several.ts';

// ── New ──────────────────────────────────────────────────────────────────

/** A font file on disk, added to its family's font (made in the catalogue shown), or to `font`. */
export async function add_font(rv: ResourceView, font?: FontInfo) {
	const made = await addFont(rv.here(), font?.key);
	if (made) rv.made(made);
}

async function duplicate_theme(rv: ResourceView, r: Resource) {
	const made = r.theme && (await duplicateTheme(r.theme));
	if (made) rv.made(made.key);
}

/** A collection in the one shown, or at the top of the window's project (or of none), shown and
    made active; F2 or a double-click names it. */
async function new_collection(rv: ResourceView) {
	const made = await newCollection(rv.collection?.key ?? null);
	if (made) rv.showCollection(made.key);
}

async function new_catalogue(rv: ResourceView) {
	const cat = await addCatalogue(rv.here());
	if (!cat) return;
	rv.choose(rv.kind, cat.id);
	// Its name typed over in the tree at once, as a new catalogue's is in Blender.
	naming.catalogue = cat.id;
	// A request for a tree that's showing it now: with none, it isn't kept for one shown later.
	setTimeout(() => { if (naming.catalogue === cat.id) naming.catalogue = null; }, 2000);
}

/** A new one selected; a theme opened in the Theme Editor too, since a new theme is JIG
    Default's look until it's changed there. */
function made(rv: ResourceView, kind: string, key: string | null): void {
	if (!key) return;
	rv.made(key);
	if (kind === 'theme') void import('#lib/editors/theme/theme-view.svelte.ts').then(({ showTheme }) => showTheme(key));
}

/** The kinds the Resource Manager lists, as File › Add makes them, filed in the
    catalogue shown and selected; then a catalogue or a collection. */
export const newItems = (rv: ResourceView): MenuButtonItem[] => [
	...makeItems(makes.filter((m) => m.new_label), (m) => ({
		id: m.id,
		label: m.new_label!(),
		icon: m.icon(),
		description: m.about?.(),
		onclick: () => void m.make(rv.here()).then((key) => made(rv, m.kind, key))
	})),
	{ id: 'catalogue', label: t('New Catalogue'), icon: 'lucide:folder-plus', separator: true, description: tip('Inside the catalogue shown'), onclick: () => void new_catalogue(rv) },
	{ id: 'collection', label: t('New Collection'), icon: 'lucide:box', description: tip('Inside the collection shown, or in the window’s project, and made active'), onclick: () => void new_collection(rv) }
];

// ── Resource ─────────────────────────────────────────────────────────────

/** What can be done to a resource: its right-click, and the Resource menu with it selected. */
function menu_items(rv: ResourceView, r: Resource | undefined): MenuButtonItem[] {
	if (!r) return [{ id: 'none', label: t('Nothing selected'), disabled: true }];
	const always = r.kind === 'skill' || r.kind === 'prompt';
	return [
		...(r.theme ? [{ id: 'duplicate', label: t('Duplicate Theme'), icon: 'lucide:copy', description: r.theme.built_in ? tip('A copy to change: a built-in theme is read only') : tip('A copy, named after it'), onclick: () => void duplicate_theme(rv, r) }] : []),
		...(r.font ? [{ id: 'font_file', label: t('Add Font File…'), icon: 'lucide:file-plus', description: tip('Another of its weights or styles'), onclick: () => add_font(rv, r.font) }] : []),
		...(r.theme || r.font ? [] : [{ id: 'open', label: r.workflow ? t('Open in Node Editor') : r.agent ? t('Open in Agents Editor') : r.dashboard ? t('Open in Dashboard Editor') : r.layout ? t('Open in Layout Editor') : r.workspace ? t('Add as Tab') : r.prompt ? t('Open in Prompts Editor') : r.image ? t('View Full Size') : t('Open in Skills Editor'), icon: r.image ? 'lucide:maximize-2' : r.workspace ? 'lucide:plus' : 'lucide:external-link', onclick: () => void rv.open(r) }]),
		...(r.image ? keptImageItems(r.key) : []),
		...(r.agent ? [{ id: 'chat', label: t('Chat with It'), icon: 'lucide:message-square', onclick: () => void rv.chat(r) }] : []),
		...(r.skill ? [{ id: 'file', label: t('Open SKILL.md'), icon: 'lucide:file-text', description: tip('In a Text Editor'), onclick: () => r.skill && void openInTextEditor(r.skill.path) }] : []),
		...(r.prompt
			? [
				{ id: 'file', label: t('Open in Text Editor'), icon: 'lucide:file-text', description: tip('Its Markdown file'), onclick: () => r.prompt && void openInTextEditor(r.prompt.path) },
				{ id: 'export', label: t('Export…'), icon: 'lucide:file-up', description: tip('Its Markdown file, named after it'), onclick: () => r.prompt && exportPrompt(r.prompt) }
			]
			: []),
		...(r.layout && isWidget(r.layout) ? [{ id: 'show', label: t('Show in Widget Area'), icon: 'lucide:app-window-mac', description: tip('The widget alone, working, in an area'), onclick: () => r.layout && void showWidgetView(r.layout.key) }] : []),
		...(r.dashboard ? [{ id: 'home', label: t('Set as Home'), icon: 'lucide:house', checked: homeDashboard() === r.dashboard.key, disabled: homeDashboard() === r.dashboard.key, description: tip('Show it on the Home tab'), onclick: () => r.dashboard && setHome(r.dashboard.key) }] : []),
		{
			id: 'move',
			label: t('Move to Catalogue'),
			icon: 'lucide:folder-input',
			disabled: !canFile(r),
			children: catalogueItems([r], rv.known)
		},
		...collectionItems([r.key], [], rv.collection),
		...assetItems(resourceTarget(r), { separator: true }),
		{ id: 'share', label: t('Share…'), icon: 'lucide:package', separator: always, disabled: !r.asset, description: r.asset ? tip('Export it as a shared package, with what it uses') : tip('Mark it as an asset first: sharing is for assets'), onclick: () => askShare([r.key]) },
		{ id: 'delete', label: deleteLabel(r), icon: 'lucide:trash-2', separator: true, disabled: !!deleteWhyNot(r), description: deleteWhyNot(r), onclick: () => rv.askDelete(r) }
	];
}

/** What's in an asset library: appended (Blender's Append), since it's never changed there; a
    workflow or prompt is linked by dragging it onto a node editor or from the Add menu. */
function library_items(rs: Resource[]): MenuButtonItem[] {
	const items = rs.flatMap((r) => (r.item ? [r.item] : []));
	return [
		{
			id: 'append',
			label: items.length > 1 ? t(['Append {n} Asset', 'Append {n} Assets'], { n: items.length }) : t('Append'),
			icon: 'lucide:copy-plus',
			description: tip('Copy it into this install, with what it uses in its library, to change it there'),
			onclick: () => void (async () => { for (const i of items) await appendAsset(i); })()
		}
	];
}

/** The Resource menu and a right-click: one's own, or what several share. */
export const resourceActions = (rv: ResourceView): MenuButtonItem[] =>
	rv.chosen.some((r) => r.library)
		? library_items(rv.chosen.filter((r) => r.library))
		: rv.chosen.length > 1
		? [...severalItems(rv.chosen, rv.known, (rs) => rv.askDeleteAll(rs)), ...collectionItems(rv.chosen.map((r) => r.key), [], rv.collection)]
		: menu_items(rv, rv.selected);

// ── View ─────────────────────────────────────────────────────────────────

/** Which columns show, as the File Browser's do: the View menu's Columns, and a heading's
    right-click. */
export const columnItems = (rv: ResourceView): MenuButtonItem[] =>
	listColumnItems(COLUMNS, rv.hidden_columns, (hidden) => (rv.space.columns_hidden = hidden), {
		extra: [fitItem(() => rv.list && rv.resize(rv.list.fitWidths()))]
	});

export function viewItems(rv: ResourceView): MenuButtonItem[] {
	const { area, space, view } = rv;
	return [
		{ id: 'list', label: t('List'), icon: 'lucide:list', checked: view.display === 'list', onclick: () => setView(area, 'display', 'list') },
		{ id: 'grid', label: t('Thumbnails'), icon: 'lucide:layout-grid', checked: view.display !== 'list', onclick: () => setView(area, 'display', 'grid') },
		{ id: 'sort', label: t('Sort By'), separator: true, children: sortItems(area, rv.sort) },
		{ id: 'columns', label: t('Columns'), icon: 'lucide:columns-3', disabled: view.display !== 'list', children: columnItems(rv) },
		{ id: 'tree', label: t('Catalogues'), keys: t('T', null, 'key'), separator: true, checked: space.tree, onclick: () => (space.tree = !space.tree) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
		filtersItem(area),
		{ id: 'refresh', label: t('Refresh'), separator: true, onclick: () => void refreshResources() },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
	];
}

// ── Keys ─────────────────────────────────────────────────────────────────

export function keydown(rv: ResourceView, e: KeyboardEvent): void {
	if (layout.hovered !== rv.area.id || typing(e) || rv.confirm || rv.confirm_many.length || e.ctrlKey || e.metaKey || e.shiftKey) return;
	const { space, chosen } = rv;
	const key = e.key.toLowerCase();
	if (e.altKey) {
		if (key !== 'a') return;
		rv.select([]);
	} else if (key === 'n') space.sidebar = !space.sidebar;
	else if (key === 't') space.tree = !space.tree;
	else if (key === 'a') rv.select(rv.shown.map((r) => r.key));
	else if (e.key === 'Delete' || key === 'x') rv.askDeleteAll(chosen.length === 1 ? chosen : chosen.filter((r) => !deleteWhyNot(r)));
	else if (!rv.step(e.key)) return;
	e.preventDefault();
}

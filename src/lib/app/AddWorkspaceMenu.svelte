<!-- Add Workspace (docs/editors/window/workspaces.md#workspaces): the top bar's + and its
     right-click menu's Add Workspace…, a mega menu as the node editor's Add is. Editor lists the
     editor types in their groups, Workspace the tiled saved workspaces by catalogue (the ones JIG
     ships among them, in Workspaces), Canvas New Canvas then the saved canvases by catalogue;
     Canvas, with none saved, and Duplicate Current act when clicked, and shown, hold one item
     doing the same; right-clicking
     a saved one renames or deletes it. The details say what the item pointed at adds. Opens on the
     tab last shown. -->
<script lang="ts" module>

    /** The tab last shown, by id, as the node editor's Add menu opens on it. */
    const last = { tab: '' };

</script>

<script lang="ts">

    import MegaMenu from '#lib/components/MegaMenu.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import type { PopupMenuItem } from '#lib/components/popup-menu.ts';
    import MenuDetails from '#lib/components/MenuDetails.svelte';
    import { editorMenu } from './editor-groups.ts';
    import { EDITORS } from './editors.ts';
    import { shippedName } from './layout/shipped-names.ts';
    import { activeWorkspace, addEditorWorkspace, addWorkspace, areas, duplicateWorkspace, savedWorkspaces, type SavedWorkspace, type WorkspaceTemplate } from './layout.svelte.ts';
    import { addSavedWorkspace, savedRowItems } from './saved-workspaces.svelte.ts';
    import { cataloguePath } from '#lib/editors/assets/library.svelte.ts';
    import { addCanvasWorkspace } from './canvas/canvas.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';

    interface Props {
        /** Where it opens: centred there, or under the button that opened it (`owner`). */
        x:       number;
        y:       number;
        owner?:  HTMLElement;
        onclose: () => void;
    }

    let { x, y, owner, onclose }: Props = $props();

    /** The editors a template's areas show, each once, in order. */
    function shows(tpl: WorkspaceTemplate): string {
        const roots = tpl.canvas ? tpl.canvas.windows.map((w) => w.root) : tpl.root ? [tpl.root] : [];
        const labels = [...new Set(roots.flatMap((r) => areas(r)).map((a) => EDITORS[a.type]?.label).filter(Boolean))];
        if (tpl.canvas) return labels.length ? tip('A canvas with windows of {editors}', { editors: listOf(labels) }) : tip('A canvas');
        return tip('Areas: {editors}', { editors: listOf(labels) });
    }

    const template = (tpl: WorkspaceTemplate): MenuButtonItem => ({
        id: `tpl:${tpl.id}`, label: shippedName(tpl.name),
        icon: tpl.icon || 'lucide:layout-dashboard',
        description: shows(tpl),
        onclick: () => addWorkspace({ ...tpl, name: shippedName(tpl.name) })
    });

    /** Saved workspaces in groups by catalogue, by path, then those in none. */
    function byCatalogue(list: SavedWorkspace[], tab: string): MenuButtonItem[] {
        const groups = new Map<string, MenuButtonItem[]>();
        for (const w of [...list].sort((a, b) => a.name.localeCompare(b.name))) {
            const at = cataloguePath(w.catalogue) ?? '';
            if (!groups.has(at)) groups.set(at, []);
            groups.get(at)!.push({ ...template(w), id: `saved:${w.key}`, label: w.name, description: w.description || shows(w), onclick: () => addSavedWorkspace(w.key), context: () => savedRowItems(w, onclose) });
        }
        const paths = [...groups.keys()].filter(Boolean).sort((a, b) => a.localeCompare(b));
        return [
            ...paths.map((p) => ({ id: `${tab}:${p}`, label: p.replaceAll('/', ' › '), children: groups.get(p)! })),
            ...(groups.has('') ? [{ id: `${tab}:`, label: t('Unassigned'), children: groups.get('')! }] : [])
        ];
    }

    const items = $derived.by((): MenuButtonItem[] => {
        const saved = savedWorkspaces();
        const canvases = saved.filter((w) => w.canvas);
        const current = activeWorkspace();
        const canvas = { id: 'canvas', label: t('Canvas'), icon: 'lucide:frame', description: tip('An empty canvas: lay out windows of editors and widgets, notes, text and pictures on a plane'), item_label: t('New Canvas'), onclick: addCanvasWorkspace };
        return [
            {
                id: 'editor', label: t('Editor'), icon: 'lucide:app-window',
                children: editorMenu(addEditorWorkspace)
            },
            canvases.length
                ? { ...canvas, onclick: undefined, children: [{ id: 'new-canvas', label: t('New Canvas'), icon: 'lucide:plus', description: canvas.description, onclick: addCanvasWorkspace }, ...byCatalogue(canvases, 'canvas')] }
                : canvas,
            {
                id: 'workspace', label: t('Workspace'), icon: 'lucide:layout-template',
                children: byCatalogue(saved.filter((w) => !w.canvas), 'saved')
            },
            {
                id: 'duplicate', label: t('Duplicate Current'), icon: 'lucide:copy', separator: true,
                description: current ? tip('A copy of “{name}”, the workspace in front: its areas and what they show', { name: current.name }) : undefined,
                onclick: duplicateWorkspace
            }
        ];
    });

    const pick = (item: MenuButtonItem) => item.onclick?.();

</script>

<MegaMenu
    title={t('Add Workspace')}
    {x}
    {y}
    corner={!!owner}
    {items}
    {owner}
    tab={last.tab}
    ontab={(id) => (last.tab = id)}
    onpick={pick}
    {onclose}
>
    {#snippet details(item: PopupMenuItem | null, path: string)}
        <MenuDetails {item} {path} none={t('Point at something to see what it adds.')} />
    {/snippet}
</MegaMenu>

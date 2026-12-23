<!-- The node editor's header. Left: View, Select, Add and Node menus, as in Blender. Middle:
     the workflow shown (browse, rename, save, close; Blender's data-block selector). Right:
     the run controls (RunControls.svelte), the queue, and the toolbar and sidebar toggles. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import type { HeaderMenu } from '#lib/app/context-menu.svelte.ts';
    import QueuePopover from '#lib/app/QueuePopover.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { setView, viewFor } from '#lib/app/interface.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { addItems, mapLeaves } from './add-items.ts';
    import { workflowIcon } from './icons.ts';
    import { exitGroup, makeGroup, toggleGroup, ungroup } from './grouping.ts';
    import { assetItems, groupTarget } from '#lib/editors/assets/asset-target.ts';
    import {
        askDeleteWorkflow, askUnlock, findOpen, lockWorkflow, refreshSaved, workflows, type Workflow
    } from './workflow.svelte.ts';
    import { closeEverywhere } from './show-workflow.ts';
    import { workflowBrowser } from './workflow-browser.ts';
    import { library, refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import type EditorCanvas from './EditorCanvas.svelte';
    import type { FrameEntry, GraphEditor } from './editor.svelte.ts';
    import { nodeSpace } from './NodeEditor.svelte';
    import RunControls, { skippedTip } from './RunControls.svelte';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:   AreaLeaf;
        wf:     Workflow | undefined;
        editor: GraphEditor | undefined;
        canvas: EditorCanvas | undefined;
    }

    let { area, wf, editor, canvas }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);

    const run = $derived(wf?.run);

    let controls = $state<RunControls>();

    // On a wall display the graph is only shown: no edits, runs, Live, cache, locking or deleting
    // (docs/editors/dashboard/wall-display.md#editors-on-a-wall).
    const wall = onWall();

    // ── Menus ────────────────────────────────────────────────────────────────

    /** Every frame, outer ones first, a nested one naming the frame it's in. */
    function frame_items(): MenuButtonItem[] {
        const out: MenuButtonItem[] = [];
        const stack: [FrameEntry, string | undefined][] = (editor?.frameTree() ?? []).map((f): [FrameEntry, string | undefined] => [f, undefined]).reverse();
        while (stack.length) {
            const [f, within] = stack.pop()!;
            out.push({ id: `frame:${f.id}`, label: f.label, hint: within && t('in {frame}', { frame: within }), icon: 'lucide:frame', onclick: () => canvas?.goToFrame(f.id) });
            for (const c of [...f.children].reverse()) stack.push([c, f.label]);
        }
        return out;
    }

    const view_items = (): MenuButtonItem[] => [
        { id: 'toolbar', label: t('Toolbar'), keys: t('T', null, 'key'), checked: space.toolbar, onclick: () => (space.toolbar = !space.toolbar) },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'grid', label: t('Grid'), checked: !!viewFor(area).grid, separator: true, onclick: () => setView(area, 'grid', !viewFor(area).grid) },
        { id: 'snap', label: t('Snap to Grid'), keys: t('Shift+Tab', null, 'key'), checked: !!viewFor(area).snap, onclick: () => setView(area, 'snap', !viewFor(area).snap) },
        { id: 'minimap', label: t('Minimap'), checked: !!viewFor(area).minimap, onclick: () => setView(area, 'minimap', !viewFor(area).minimap) },
        { id: 'all', label: t('Frame All'), keys: t('Home', null, 'key'), separator: true, onclick: () => canvas?.frameAll() },
        { id: 'selected', label: t('Frame Selected'), onclick: () => canvas?.frameSelected() },
        { id: 'frames', label: t('Go to Frame'), disabled: !editor?.nodes.some((n) => n.type === 'frame'), children: frame_items() },
        ...(wall ? [] : [{ id: 'live', label: t('Live'), icon: 'lucide:zap', separator: true, checked: !!space.live, disabled: !wf, description: t('Run the Viewer, else the Group Output, again as you change the workflow'), onclick: () => (space.live = !space.live) },
        { id: 'cache', label: t('Cache'), icon: 'lucide:database', disabled: !wf, children: controls?.cacheItems() ?? [] }]),
        { id: 'undim', label: t('Clear Skipped Dimming'), icon: 'lucide:route-off', disabled: !run?.skipped.size, description: skippedTip(), onclick: () => run?.clearSkipped() },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    const select_items = (): MenuButtonItem[] => [
        { id: 'all', label: t('All'), keys: t('A', null, 'key'), onclick: () => editor?.select('all') },
        { id: 'none', label: t('None'), keys: t('Alt+A', null, 'key'), onclick: () => editor?.select('none') },
        { id: 'invert', label: t('Invert'), keys: t('Ctrl+I', null, 'key'), onclick: () => editor?.select('invert') }
    ];

    const add_items = (): MenuButtonItem[] =>
        editor
            ? mapLeaves(addItems(editor), (n) => ({ ...n, onclick: () => canvas?.add(n.id) }))
            : [];

    function node_items(): MenuButtonItem[] {
        if (!editor) return [];
        const ed = editor;
        const in_group = ed.path.length > 1;
        // A linked group can't be changed here (docs/graph/groups.md#linked-workflows).
        const ro = ed.readonly;
        const selected = ed.nodes.some((n) => n.selected);
        return [
            { id: 'group', label: t('Make Group'), keys: t('Ctrl+G', null, 'key'), disabled: ro, onclick: () => makeGroup(ed) },
            { id: 'ungroup', label: t('Ungroup'), keys: t('Ctrl+Alt+G', null, 'key'), disabled: ro, onclick: () => ungroup(ed) },
            { id: 'toggle', label: t('Enter / Exit Group'), keys: t('Tab', null, 'key'), onclick: () => toggleGroup(ed) },
            { id: 'exit', label: t('Exit Group'), keys: t('Ctrl+Tab', null, 'key'), disabled: !in_group, onclick: () => exitGroup(ed) },
            ...(wall ? [] : assetItems(groupTarget(ed), { separator: true })),
            { id: 'mute', label: t('Toggle Mute'), keys: t('M', null, 'key'), separator: true, disabled: ro, onclick: () => ed.toggleMute() },
            { id: 'collapse', label: t('Toggle Collapse'), keys: t('H', null, 'key'), disabled: ro, onclick: () => ed.toggleUI('collapsed') },
            { id: 'hide', label: t('Toggle Unused Sockets'), keys: t('Ctrl+H', null, 'key'), disabled: ro, onclick: () => ed.toggleUI('hide_unused') },
            { id: 'preview', label: t('Toggle Node Preview'), keys: t('Shift+H', null, 'key'), disabled: ro, onclick: () => ed.togglePreview() },
            { id: 'frame', label: t('Join in New Frame'), keys: t('Ctrl+J', null, 'key'), separator: true, disabled: ro, onclick: () => ed.joinInFrame() },
            { id: 'unframe', label: t('Remove from Frame'), keys: t('Alt+P', null, 'key'), disabled: ro, onclick: () => ed.removeFromFrames() },
            { id: 'add', label: t('Add…'), keys: t('Shift+A', null, 'key'), separator: true, disabled: ro, onclick: () => canvas?.openAddMenu() },
            { id: 'grab', label: t('Move'), keys: t('G', null, 'key'), disabled: ro || !selected, onclick: () => canvas?.startGrab() },
            { id: 'rename', label: t('Rename'), keys: t('F2', null, 'key'), disabled: ro || !selected, onclick: () => canvas?.rename() },
            { id: 'swap', label: t('Swap…'), keys: t('Shift+S', null, 'key'), disabled: ro || !selected, onclick: () => canvas?.openSwapMenu() },
            { id: 'copy', label: t('Copy'), keys: t('Ctrl+C', null, 'key'), separator: true, disabled: !selected, onclick: () => canvas?.copy() },
            { id: 'paste', label: t('Paste'), keys: t('Ctrl+V', null, 'key'), disabled: !ed.canPaste, onclick: () => canvas?.paste() },
            { id: 'duplicate', label: t('Duplicate'), keys: t('Shift+D', null, 'key'), disabled: ro || !selected, onclick: () => canvas?.duplicate() },
            { id: 'delete', label: t('Delete'), keys: t('X', null, 'key'), separator: true, disabled: ro, onclick: () => canvas?.deleteSelected() },
            { id: 'dissolve', label: t('Delete with Reconnect'), keys: t('Ctrl+X', null, 'key'), disabled: ro, onclick: () => ed.dissolveSelected() },
            // The group's annotations, one step (docs/editors/annotations.md#in-the-node-editor).
            { id: 'clear-annotations', label: t('Delete Annotations'), icon: 'lucide:eraser', disabled: ro || !ed.annotations.length, onclick: () => { ed.annotations = []; } },
            ...(wall ? [] : [lock_item(true), delete_item()])
        ];
    }

    const menus = (): HeaderMenu[] => [
        { id: 'view', label: t('View'), items: view_items },
        { id: 'select', label: t('Select'), items: select_items, disabled: !wf },
        { id: 'add', label: t('Add'), items: add_items, searchable: true, disabled: !wf || editor?.readonly, open: (button) => canvas?.openAddMenu(undefined, button) },
        { id: 'node', label: t('Node'), items: node_items, disabled: !wf }
    ];

    /** Lock or Unlock the workflow (docs/graph/model.md#locked-workflows). */
    function lock_item(separator = false): MenuButtonItem {
        const w = wf;
        if (w?.doc.locked) return { id: 'unlock', label: t('Unlock Workflow…'), icon: 'lucide:lock-open', separator, onclick: () => askUnlock(w.id, w.name) };
        return { id: 'lock', label: t('Lock Workflow'), icon: 'lucide:lock', separator, disabled: !w, onclick: () => w && lockWorkflow(w) };
    }

    /** Delete the workflow shown, asking first (docs/editors/resource-manager.md#deleting). */
    function delete_item(w: { id: string; name: string; locked?: boolean } | undefined = wf && { id: wf.id, name: wf.name, locked: wf.doc.locked }): MenuButtonItem {
        return {
            id: 'delete-workflow',
            label: t('Delete Workflow…'),
            icon: 'lucide:trash-2',
            disabled: !w || w.locked,
            description: w?.locked ? tip('Locked: unlock it to delete it') : undefined,
            onclick: () => w && askDeleteWorkflow(w.id, w.name)
        };
    }

    /** The browser's right-click for a workflow: Close while it's open, and Delete. */
    function row_items(id: string): MenuButtonItem[] {
        const w = findOpen(id);
        const s = workflows.saved.find((x) => x.id === id);
        return [
            ...(w ? [{
                id: 'close', label: t('Close'), icon: 'lucide:x', disabled: w.dirty,
                description: w.dirty ? tip('It has unsaved changes: show it to save or close it') : tip('Wherever it’s shown'),
                onclick: () => closeEverywhere(w)
            }] : []),
            ...(wall ? [] : [{ ...delete_item({ id, name: w?.name ?? s?.name ?? id, locked: w ? w.doc.locked : s?.locked }), separator: !!w }])
        ];
    }

    // ── Workflow selector ────────────────────────────────────────────────────

    const show = (id: string) => { space.workflow = id; };

    /** Blender's ID browser for workflows, as a mega menu (`workflowBrowser`). */
    const browse_menu = () => workflowBrowser(wf, show, row_items);

    /** Before it opens: the saved list again, and the assets if they're not read yet. */
    function browsed() {
        void refreshSaved();
        if (!library.loaded) void refreshLibrary();
    }

    let confirm_close = $state(false);

    /** Close the workflow everywhere it's shown. */
    function close() {
        if (wf) closeEverywhere(wf);
    }

</script>

<AreaHeader {area} {menus}>

    {#snippet centre()}
        <DataBlockSelector
            icon={wf ? workflowIcon({ usage: wf.doc.groups[wf.doc.rootId]?.usage }) : 'lucide:workflow'}
            noun={t('workflow')}
            heading={t('Workflows')}
            browser={browse_menu}
            onbrowse={browsed}
            name={wf?.name}
            onrename={wall ? undefined : (n) => { if (wf) wf.name = n; }}
            dirty={wf?.dirty}
            locked={wf?.doc.locked}
            onsave={wf && !wf.doc.locked && !wall ? () => wf?.save() : undefined}
            save_disabled={wf?.busy}
            onclose={() => (wf?.dirty ? (confirm_close = true) : close())}
            close_title={t('Close this workflow')}
        >
            {#snippet extra()}
                {#if wf?.doc.locked && !wall}
                    <Button size="xs" compact variant="ghost" icon="lucide:lock" aria_label={t('Unlock')} tooltip={tip('Locked: nothing can change it. Click to unlock.')} onclick={() => wf && askUnlock(wf.id, wf.name)} />
                {/if}
            {/snippet}
        </DataBlockSelector>
    {/snippet}

    {#snippet right()}
        {#if wf && !wall}
            <RunControls bind:this={controls} {area} {wf} {editor} />
        {/if}
        <QueuePopover workflow={wf?.id} />
        <div class="nh-sep" aria-hidden="true"></div>
        <Button
            size="xs" compact
            variant={viewFor(area).snap ? 'solid' : 'ghost'}
            icon="lucide:magnet"
            aria_label={t('Snap to grid')}
            tooltip={tip('Snap nodes to the grid as they move ({key})', { key: t('Shift+Tab', null, 'key') })}
            onclick={() => setView(area, 'snap', !viewFor(area).snap)}
        />
        <HeaderToggles
            toolbar={{ shown: space.toolbar, onclick: () => (space.toolbar = !space.toolbar), tooltip: tip('Toolbar: the node list ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<ConfirmDialog
    bind:open={confirm_close}
    title={t('Close without saving?')}
    description={t('“{name}” has changes that haven\'t been saved.', { name: wf?.name })}
    variant="danger"
    confirm_label={t('Close')}
    onconfirm={() => { confirm_close = false; close(); }}
    oncancel={() => (confirm_close = false)}
    onclose={() => (confirm_close = false)}
/>

<style>

    .nh-sep {
        width:      var(--border-width-sm);
        height:     1rem;
        margin:     0 var(--space-3xs);
        background: var(--colour-border-default);
    }

</style>

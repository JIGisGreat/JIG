<!-- Blender's top bar: the JIG, File, Edit and Help menus, the workspace tabs (scrolled sideways), or
     while an area is maximized, Back to Previous in their place (E37), then the project selector, folded into its icon unless kept open, and the tray. Double-click a tab
     to rename it, drag it to reorder, right-click it for more; right-click elsewhere on the bar
     for its menus. A tab shows its icon, what its editors have unsaved, a pulsing mark when one
     of them shows where an agent is waiting for an answer, and what finished or failed there since
     it was last open (docs/editors/window/status-bar.md#system-notifications). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import AboutDialog from './AboutDialog.svelte';
    import JigMark from './JigMark.svelte';
    import WorkspaceIconDialog from './WorkspaceIconDialog.svelte';
    import ProjectSelector from './ProjectSelector.svelte';
    import Tray from './tray/Tray.svelte';
    import { interfacePrefs } from './interface.svelte.ts';
    import { iconColour } from './appearance.svelte.ts';
    import { openContextMenu } from './context-menu.svelte.ts';
    import { editable } from './editable.ts';
    import AddWorkspaceMenu from './AddWorkspaceMenu.svelte';
    import {
        activeWorkspace, deleteWorkspace, duplicateWorkspace, layout, moveWorkspace, renameWorkspace, toggleMaximized, workspaceName, type Workspace
    } from './layout.svelte.ts';
    import { currentWorkflow } from './sharing.svelte.ts';
    import { restoreDefault } from './defaults.ts';
    import { topBar, topMenus } from './top-menus.svelte.ts';
    import { withQuickItems } from './quick-items.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Badge from '#lib/components/Badge.svelte';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { sideScroll } from '#lib/utils/side_scroll.ts';
    import { refreshSaved } from '#lib/graph/workflow.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { convertToCanvas } from './canvas/canvas.svelte.ts';
    import { line_start } from '#lib/utils/popup_style.ts';
    import SaveWorkspaceDialog from './SaveWorkspaceDialog.svelte';
    import { savedWorkspaceItems, savingWorkspace } from './saved-workspaces.svelte.ts';
    import { TabDrag } from './tab-drag.svelte.ts';
    import { showWhole } from './tab-in-view.ts';
    import { TabMarks } from './tab-marks.svelte.ts';
    import { TabStrip } from './tab-strip.svelte.ts';

    let renaming = $state<string | null>(null);
    /** The workspace whose icon is being chosen. */
    let picking = $state<string | null>(null);
    const drag = new TabDrag();
    // The tab being renamed or given an icon stays in view
    // (docs/editors/window/workspaces.md#workspaces).
    let strip = $state<HTMLElement>();
    $effect(() => { if (renaming) showWhole(strip, renaming); });
    // So is the one shown, however it was chosen: Ctrl+PageUp and Ctrl+PageDown, the overflow
    // list, the palette.
    $effect(() => { const id = layout.active; if (strip) showWhole(strip, id); });

    const tabStrip = new TabStrip(() => strip);

    /** Add Workspace's menu, under + (`owner`) or centred where the bar was right-clicked. */
    let adding = $state<{ x: number; y: number; owner?: HTMLElement } | null>(null);

    function toggle_adding(e: MouseEvent) {
        const owner = e.currentTarget as HTMLElement, r = owner.getBoundingClientRect();
        adding = adding ? null : { x: line_start(r), y: r.bottom + 2, owner };
    }

    function tab_menu(id: string): MenuButtonItem[] {
        const at = layout.workspaces.findIndex((w) => w.id === id);
        // Home is always first and stays as it is (docs/editors/dashboard/home.md).
        const home = !!layout.workspaces[at]?.home;
        const first = layout.workspaces[0]?.home ? 1 : 0;
        return [
            { id: 'rename', label: t('Rename'), icon: 'lucide:pencil', disabled: home, onclick: () => (renaming = id) },
            { id: 'icon', label: t('Icon…'), icon: 'lucide:smile-plus', disabled: home, onclick: () => (picking = id) },
            { id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', onclick: () => { layout.active = id; duplicateWorkspace(); } },
            { id: 'canvas', label: t('Convert to Canvas'), icon: 'lucide:frame', disabled: home || !!layout.workspaces[at]?.canvas, onclick: () => convertToCanvas(id) },
            ...(layout.workspaces[at] ? savedWorkspaceItems(layout.workspaces[at]) : []),
            { id: 'left', label: t('Move Left'), icon: 'lucide:arrow-left', separator: true, disabled: home || at <= first, onclick: () => moveWorkspace(id, at - 1) },
            { id: 'right', label: t('Move Right'), icon: 'lucide:arrow-right', disabled: home || at === layout.workspaces.length - 1, onclick: () => moveWorkspace(id, at + 1) },
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: home || layout.workspaces.length < 2, onclick: () => deleteWorkspace(id) }
        ];
    }

    const tabs = new TabMarks();

    /** Right-click on the bar: its menus as submenus, and Add Workspace (ab49). A tab and the
        menus' own buttons give theirs. */
    function bar_menu(e: MouseEvent) {
        if (e.defaultPrevented || e.shiftKey || e.ctrlKey || e.metaKey || editable(e.target)) return;
        e.preventDefault();
        void refreshSaved();
        const items: MenuButtonItem[] = [
            // Add to Quick Menu on their commands' right-click, into Global's
            // (docs/editors/preferences/interface.md#pies).
            ...withQuickItems(topMenus().map((m) => ({ id: m.id, label: m.label, children: m.items() })), 'top', 'global', [], [t('Top Bar')]),
            { id: 'add-workspace', label: t('Add Workspace…'), icon: 'lucide:plus', separator: true, onclick: () => (adding = { x: e.clientX, y: e.clientY }) }
        ];
        openContextMenu(e.clientX, e.clientY, items, t('Top Bar'));
    }

    function tab_contextmenu(e: MouseEvent, id: string) {
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, tab_menu(id), t('Workspace'));
    }

    /** The tabs are one Tab stop, the one shown; the arrow keys go between them, Home and End to
        the first and last, and Enter or Space shows the one with focus. */
    function tab_key(e: KeyboardEvent, ws: Workspace) {
        if (tabStrip.arrows(e)) return;
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            layout.active = ws.id;
        } else if (e.key === 'F2' && !ws.home) {
            e.preventDefault();
            renaming = ws.id;
        }
    }

    function commit(id: string, input: HTMLInputElement) {
        if (renaming !== id) return;
        renaming = null;
        if (input.value.trim()) renameWorkspace(id, input.value);
        showWhole(strip, id);
    }

    function focus_input(el: HTMLElement) {
        const input = el.querySelector('input');
        input?.focus({ preventScroll: true });
        input?.select();
    }

</script>

<div class="tb" role="toolbar" aria-label={t('Top bar')} tabindex="-1" oncontextmenu={bar_menu}>
    <div class="tb-menus" onclickcapture={refreshSaved} role="presentation" data-menubar>
        {#each topMenus() as m (m.id)}
            <MenuButton size="xs" compact aria_label={m.label} items={() => withQuickItems(m.items(), 'top', 'global', [m.id], [t('Top Bar'), m.label])}>{#if m.id === 'jig'}<JigMark height="1.2em" />{:else}{m.label}{/if}</MenuButton>
        {/each}
    </div>

    {#if activeWorkspace()?.maximized}
        <Button size="xs" compact icon="lucide:arrow-left" tooltip={tip("Show the workspace's areas again (Ctrl+Space)")} onclick={() => toggleMaximized(activeWorkspace()!.maximized!)}>{t('Back to Previous')}</Button>
    {:else}
        <div class="tb-tabs" class:past-start={tabStrip.past.start} class:past-end={tabStrip.past.end} bind:this={strip} role="tablist" aria-label={t('Workspaces')} tabindex="-1" ondragover={drag.over} ondrop={drag.drop} ondragleave={drag.leave} {@attach sideScroll((at, strip) => at === strip)} {@attach tabStrip.watch}>
            {#each layout.workspaces as ws, i (ws.id)}
                {@const icon = ws.home ? 'lucide:house' : ws.icon}
                <!-- A slot that stays while the tab and its name field take turns in it: what the
                     strip holds never changes during a rename, which in Firefox rebuilt the strip
                     and lost its scroll. -->
                <div class="tb-slot" role="presentation" data-ws={ws.id}>
                {#if renaming === ws.id}
                    <div class="tb-rename" use:focus_input>
                        <TextField
                            compact
                            aria_label={t('Workspace name')}
                            value={ws.name}
                            onblur={(e) => commit(ws.id, e.currentTarget as HTMLInputElement)}
                            onkeydown={(e) => {
                                e.stopPropagation();
                                if (e.key === 'Enter') commit(ws.id, e.currentTarget as HTMLInputElement);
                                if (e.key === 'Escape') renaming = null;
                            }}
                        />
                    </div>
                {:else}
                    <!-- A div, not a button: Firefox can't start a drag on a button (d7e9). -->
                    <div
                        role="tab"
                        tabindex={ws.id === layout.active ? 0 : -1}
                        class="tb-tab"
                        class:is-active={ws.id === layout.active}
                        aria-selected={ws.id === layout.active}
                        class:is-home={ws.home}
                        class:lands-before={drag.landing === i}
                        class:lands-after={drag.landing === layout.workspaces.length && i === layout.workspaces.length - 1}
                        data-at={i}
                        draggable={!ws.home}
                        data-tooltip={tabs.title(ws)}
                        onclick={() => (layout.active = ws.id)}
                        onkeydown={(e) => tab_key(e, ws)}
                        ondblclick={() => { if (!ws.home) renaming = ws.id; }}
                        oncontextmenu={(e) => tab_contextmenu(e, ws.id)}
                        ondragstart={(e) => { drag.dragged = ws.id; e.dataTransfer?.setData('text/plain', workspaceName(ws)); dragLabel(e, workspaceName(ws)); }}
                        ondragend={drag.end}
                    >{#if icon}<span class="tb-icon"><Icon {icon} size="0.8rem" colour={ws.home ? 'currentColor' : iconColour(ws.icon_colour)} /></span>{/if}<span class="tb-name">{workspaceName(ws)}</span>{#if tabs.asking[ws.id]}<span class="tb-asking win-asking" aria-label={t('(waiting for your answer)')}><Icon icon="lucide:shield-question" size="0.75rem" colour="currentColor" /></span>{/if}{#if tabs.ended[ws.id]?.failed.length}<span class="tb-ended tb-failed" aria-label={t('(failed: {names})', { names: tabs.quoted(tabs.ended[ws.id].failed) })}><Icon icon="lucide:circle-x" size="0.75rem" colour="currentColor" /></span>{/if}{#if tabs.ended[ws.id]?.done.length}<span class="tb-ended tb-done" aria-label={t('(finished: {names})', { names: tabs.quoted(tabs.ended[ws.id].done) })}><Icon icon="lucide:circle-check" size="0.75rem" colour="currentColor" /></span>{/if}{#if tabs.marks[ws.id]?.length === 1}<span class="tb-dirty" aria-label={t('(unsaved changes)')}>●</span>{:else if tabs.marks[ws.id]?.length}<span class="tb-count" aria-label={t(['({n} with unsaved changes)', '({n} with unsaved changes)'], { n: tabs.marks[ws.id].length })}><Badge type="count" colour="warning" compact count={tabs.marks[ws.id].length} /></span>{/if}</div>
                {/if}
                </div>
            {/each}
            <Button size="xs" compact variant={adding?.owner ? 'solid' : 'ghost'} icon="lucide:plus" aria_label={t('Add workspace')} tooltip={tip('Add workspace')} onclick={toggle_adding} />
        </div>
        {#if tabStrip.past.start || tabStrip.past.end}
            <!-- Every workspace in a list, while the strip can't show them all. -->
            <MenuButton size="xs" compact icon="lucide:chevrons-down" aria_label={t('All workspaces')} tooltip={tip('All workspaces: the strip can’t show them all')} heading={t('Workspaces')} items={tabStrip.listed} />
        {/if}
    {/if}
    <ProjectSelector />
    {#if interfacePrefs.tray}<Tray />{/if}
</div>

{#if adding}
    <AddWorkspaceMenu x={adding.x} y={adding.y} owner={adding.owner} onclose={() => (adding = null)} />
{/if}

{#if savingWorkspace.id || savingWorkspace.renaming}
    <SaveWorkspaceDialog id={savingWorkspace.id} renaming={savingWorkspace.renaming} onclose={() => { savingWorkspace.id = null; savingWorkspace.renaming = null; }} />
{/if}

{#if picking}
    {@const id = picking}
    <WorkspaceIconDialog {id} onchange={() => showWhole(strip, id)} onclose={() => (picking = null)} />
{/if}

{#if topBar.confirm_revert}
    {@const wf = currentWorkflow()}
    <ConfirmDialog
        open
        title={t('Revert “{name}” to the default?', { name: wf?.name ?? '' })}
        description={t('Your changes to it, saved or not, are lost. To keep them, duplicate it first.')}
        variant="danger"
        confirm_label={t('Revert')}

        onconfirm={() => { topBar.confirm_revert = false; if (wf) void restoreDefault(wf.id, wf.name); }}
        oncancel={() => (topBar.confirm_revert = false)}
        onclose={() => (topBar.confirm_revert = false)}
    />
{/if}

<AboutDialog />

<style>

    .tb {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        height:      var(--window-header-height);
        padding:     0 var(--space-xs);
        min-width:   0;
        /* What narrows with the window measures the bar: the project's name, the tray's clock. */
        container:   top-bar / inline-size;
    }

    /* The menus and the project selector stay put, set apart by a line; the tabs scroll between. */
    .tb-menus { display: flex; flex: none; gap: inherit; padding-inline-end: var(--space-sm); border-inline-end: var(--border-width-sm) solid var(--colour-border-default); }

    .tb-tabs {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        min-width:   0;
        overflow-x:  auto;
        scrollbar-width: none;
        /* physical: the gradients' direction, which a right-to-left page turns round */
        --tb-end:    right;
        --tb-fade:   1.5rem;
    }

    :global(:root[dir='rtl']) .tb-tabs { --tb-end: left; } /* physical: as above */

    /* Tabs scrolled past an end fade out there, so one cut short reads as more to come. */
    .tb-tabs.past-end              { mask-image: linear-gradient(to var(--tb-end), black calc(100% - var(--tb-fade)), transparent); }
    .tb-tabs.past-start            { mask-image: linear-gradient(to var(--tb-end), transparent, black var(--tb-fade)); }
    .tb-tabs.past-start.past-end   { mask-image: linear-gradient(to var(--tb-end), transparent, black var(--tb-fade), black calc(100% - var(--tb-fade)), transparent); }

    .tb-tab {
        all:           unset;
        box-sizing:    border-box;
        height:        calc(var(--window-header-height) - 6px);
        padding:       0 var(--space-sm);
        border-radius: var(--radius-sm);
        font-family:   inherit;
        font-size:     var(--font-size-xs);
        line-height:   calc(var(--window-header-height) - 6px);
        white-space:   nowrap;
        color:         var(--colour-text-secondary);
        cursor:        pointer;
        user-select:   none;
        /* `all: unset` takes away what makes a draggable element drag in Chromium. */
        -webkit-user-drag: element;
    }

    .tb-tab.is-home { -webkit-user-drag: none; }

    /* Where a dragged tab lands: a line in the gap, as a multi-input socket shows where a link
       goes (E35). */
    .tb-tab { position: relative; }

    .tb-tab.lands-before::before,
    .tb-tab.lands-after::after {
        content:        '';
        position:       absolute;
        top:            var(--space-3xs);
        bottom:         var(--space-3xs);
        width:          2px;
        border-radius:  1px;
        background:     var(--colour-text-primary);
        pointer-events: none;
    }

    .tb-tab.lands-before::before { inset-inline-start:  calc(var(--space-3xs) / -2 - 1px); }
    .tb-tab.lands-after::after   { inset-inline-end: 0; } /* inside, as the strip clips past its end */

    .tb-tab:hover        { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .tb-tab.is-active    { background: var(--colour-bg-base); color: var(--colour-text-primary); }
    .tb-tab:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tb-dirty {
        margin-inline-start: var(--space-3xs);
        color:       var(--colour-feedback-warning);
        font-size:   var(--font-size-xs);
    }

    .tb-icon { display: inline-flex; margin-inline-end: var(--space-3xs); vertical-align: middle; }

    .tb-asking {
        display:        inline-flex;
        margin-inline-start:    var(--space-3xs);
        vertical-align: middle;
        border-radius:  var(--radius-circle);
        color:          var(--colour-feedback-warning);
    }

    /* Pulses a few times as it arrives, then stays until the workspace is opened. */
    .tb-ended {
        display:        inline-flex;
        margin-inline-start:    var(--space-3xs);
        vertical-align: middle;
        border-radius:  var(--radius-circle);
        animation:      tb-arrived 1.6s ease-in-out 3;
    }

    .tb-done   { color: var(--colour-feedback-success); }
    .tb-failed { color: var(--colour-feedback-error); }

    @keyframes tb-arrived {
        50% { box-shadow: 0 0 0 3px color-mix(in srgb, currentColor 45%, transparent); }
    }

    :global(:root[data-motion='reduce']) .tb-ended { animation: none; }

    .tb-count { display: inline-flex; margin-inline-start: var(--space-3xs); vertical-align: middle; line-height: 1; }

    .tb-slot   { display: flex; flex: none; }

    /* A long name is cut short, so one tab can't take the strip. */
    .tb-name {
        display:        inline-block;
        max-width:      12rem;
        overflow:       hidden;
        text-overflow:  ellipsis;
        vertical-align: top;
    }
    .tb-rename { width: 12ch; }

</style>

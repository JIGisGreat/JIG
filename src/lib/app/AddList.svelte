<!-- A toolbar's Add list (E75), the Node Editor's (graph/ToolPanel.svelte), a canvas's
     (canvas/CanvasToolPanel.svelte) and a dashboard's (editors/dashboard/DashboardTools.svelte): what's above it (the annotate tools), a search, then a section
     per menu, folded as they're left, kept with the area. An entry is found by its name, its
     section's and its keywords, and is added when clicked or dragged where it's let go; one with a
     right-click menu of its own (`context`, as a menu item's) opens it. Each section's entries are a
     `VirtualList` drawn only where they're in view, short sections too. -->
<script lang="ts" module>

    import type { PopupMenuItem } from '#lib/components/popup-menu.ts';

    export interface AddSection {
        /** What its folding is kept by. */
        key:     string;
        title:   string;
        entries: PopupMenuItem[];
    }

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { ranked } from '#lib/utils/search.ts';
    import { openContextMenu } from './context-menu.svelte.ts';

    interface Props {
        sections:     AddSection[];
        /** The folded sections, kept with the area, and a section folded or opened. */
        closed:       Record<string, boolean> | undefined;
        onfold:       (key: string, closed: boolean) => void;
        onadd:        (section: string, entry: PopupMenuItem) => void;
        /** What a drag of an entry carries: its type (or the type for each entry, '' for one that
            can't be dragged), and its data for an entry of a section. */
        drag_type:    string | ((section: string, entry: PopupMenuItem) => string);
        drag_data:    (section: string, entry: PopupMenuItem) => string;
        tooltip:      (entry: PopupMenuItem) => string;
        search_label: string;
        empty:        string;
        icon?:        string;
        /** What's above the search. */
        tools?:       Snippet;
    }

    let { sections, closed, onfold, onadd, drag_type, drag_data, tooltip, search_label, empty, icon = 'lucide:grip-vertical', tools }: Props = $props();

    let query = $state('');

    const shown = $derived(
        sections
            .map((s) => ({ ...s, entries: ranked(s.entries, query, (e) => [e.label, s.title, e.keywords]) }))
            .filter((s) => s.entries.length)
    );

    const typeOf = (section: string, entry: PopupMenuItem) => (typeof drag_type === 'string' ? drag_type : drag_type(section, entry));

    function keydown(e: KeyboardEvent, section: string, entry: PopupMenuItem) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onadd(section, entry);
        }
    }

    /** An entry's own right-click menu, if it has one; else the window's. */
    function contextmenu(e: MouseEvent, entry: PopupMenuItem) {
        const items = entry.context?.() ?? [];
        if (!items.length) return;
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, items, entry.label);
    }

</script>

<div class="al nowheel">
    {#if tools}
        <div class="al-tools">{@render tools()}</div>
    {/if}
    <div class="al-search">
        <SearchInput compact fill aria_label={search_label} bind:value={query} />
    </div>
    <div class="al-list">
        {#each shown as { key, title, entries } (key)}
            {@const open = !!query.trim() || !closed?.[key]}
            <CollapsibleSection compact {title} {open} ontoggle={(open) => onfold(key, !open)}>
                <!-- Only open sections are drawn: with every node type, the list was slow to open (6a01).
                     And of every section, only what's in view, short ones too: 2,000 workflows took
                     seconds, and 725 node types drawn whole most of the 200 ms opening it took (E116). -->
                {#if open}
                    <div class="al-entries" role="list">
                        <VirtualList items={entries} key={(e) => e.id} all_below={0}>
                            {#snippet children(entry)}
                                <div
                                    class="al-entry"
                                    role="button"
                                    tabindex="0"
                                    draggable={typeOf(key, entry) ? 'true' : 'false'}
                                    data-tooltip={tooltip(entry)}
                                    onclick={() => onadd(key, entry)}
                                    onkeydown={(e) => keydown(e, key, entry)}
                                    oncontextmenu={(e) => contextmenu(e, entry)}
                                    ondragstart={(e) => {
                                        const type = typeOf(key, entry);
                                        if (!type) return;
                                        e.dataTransfer?.setData(type, drag_data(key, entry));
                                        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'copy';
                                        dragLabel(e, entry.label);
                                    }}
                                >
                                    <Icon icon={entry.icon ?? icon} size="0.875em" colour="var(--colour-text-tertiary)" />
                                    <div class="al-label">{entry.label}</div>
                                </div>
                            {/snippet}
                        </VirtualList>
                    </div>
                {/if}
            </CollapsibleSection>
        {:else}
            <div class="al-empty">{empty}</div>
        {/each}
    </div>
</div>

<style>

    /* Docked at the left of the editor, like Blender's toolbar region. */
    .al {
        display:        flex;
        flex-direction: column;
        min-height:     0;
    }

    .al-tools {
        padding:          var(--space-xs);
        border-block-end: 1px solid var(--colour-border-default);
    }

    .al-search { padding: var(--space-xs); }

    .al-list {
        flex:       1;
        overflow-y: auto;
        padding:    0 var(--space-xs) var(--space-xs);
    }

    .al-entries { padding-block-end: var(--space-2xs); }

    .al-entry {
        display:          flex;
        align-items:      center;
        gap:              var(--space-2xs);
        height:           var(--control-compact-height);
        margin-block-end: 1px;
        padding:          0 var(--space-2xs);
        border-radius:    calc(var(--radius-sm) * var(--list-item-roundness));
        cursor:           grab;
        user-select:      none;
    }

    .al-entry:hover         { background: var(--colour-state-hover); }
    .al-entry:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }
    .al-entry:active        { cursor: grabbing; }

    .al-label {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .al-empty { padding: var(--space-xs); color: var(--colour-text-tertiary); }

</style>

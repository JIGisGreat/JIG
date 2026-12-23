<!-- MegaMenu's side: its title over the menu's top-level submenus as tabs. Hovering a tab shows
     it after a moment, so the pointer crossing others on its way to the items doesn't change it;
     clicking shows it at once. A tab that acts (`action`) does so when clicked, the faster way than
     its body's one item; its description a tooltip when there's no details panel to say it. -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import type { MegaTab } from './mega-menu.ts';
    import type { PopupMenuItem } from './popup-menu.ts';

    interface Props {
        title?:    string;
        tabs:      MegaTab[];
        /** The tab shown, lit unless a search is. */
        current:   MegaTab | undefined;
        searching: boolean;
        /** Whether the keys are on the tabs rather than the items. */
        keyed:     boolean;
        /** Descriptions of tabs that act as tooltips, when no panel shows them. */
        tooltips:  boolean;
        /** A tab to show: hovered, or `clicked`. */
        onshow:    (id: string, clicked: boolean) => void;
        /** A tab that acts, clicked. */
        onact:     (item: PopupMenuItem) => void;
    }

    let { title, tabs, current, searching, keyed, tooltips, onshow, onact }: Props = $props();

    let timer: ReturnType<typeof setTimeout> | undefined;
    function hover(id: string) {
        clearTimeout(timer);
        if (searching) return;
        timer = setTimeout(() => onshow(id, false), 90);
    }
    $effect(() => () => clearTimeout(timer));

</script>

<div class="mega-side">
    {#if title}<div class="mega-title">{title}</div>{/if}
    <!-- Tabs, though the keys stay in the search: Up and Down there choose one (MegaMenu). -->
    <div class="mega-tabs" role="tablist" aria-label={title} aria-orientation="vertical">
        {#each tabs as tab (tab.id)}
            {#if tab.separator}<div class="mega-sep" role="presentation"></div>{/if}
            <button
                type="button"
                role="tab"
                class="mega-tab"
                class:is-action={!!tab.action}
                class:is-active={!searching && tab === current}
                class:is-keyed={!searching && tab === current && keyed}
                aria-selected={!searching && tab === current}
                disabled={tab.action?.disabled}
                data-tooltip={tooltips ? tab.action?.description : undefined}
                onclick={() => { clearTimeout(timer); if (tab.action) onact(tab.action); else onshow(tab.id, true); }}
                onpointerenter={() => hover(tab.id)}
                onpointerleave={() => clearTimeout(timer)}
            >
                {#if tab.icon}<Icon icon={tab.icon} size="1em" colour="currentColor" />{/if}
                <div class="mega-label">{tab.label}</div>
            </button>
        {/each}
    </div>
</div>

<style>

    .mega-side {
        grid-row:       1 / -1;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        min-height:     0;
        padding-inline-end: var(--space-xs);
        border-inline-end:  var(--border-width-sm) solid var(--colour-border-default);
    }

    /* As tall as the search beside it, so the tabs start level with the columns. */
    .mega-title {
        flex:        none;
        padding:     var(--space-2xs) var(--space-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        user-select: none;
    }

    .mega-tabs {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        flex:           1;
        min-height:     0;
        overflow-y:     auto;
    }

    .mega-tab {
        all:           unset;
        box-sizing:    border-box;
        flex:          none;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-md);
        color:         var(--colour-text-secondary);
        cursor:        pointer;
    }

    .mega-tab:disabled      { opacity: 0.5; cursor: default; }
    .mega-tab:hover:not(:disabled) { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .mega-tab:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .mega-tab.is-active     { background: var(--colour-primary-subtle); color: var(--colour-primary); }
    .mega-tab.is-keyed      { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-primary); }

    .mega-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .mega-sep {
        flex:       none;
        height:     var(--border-width-sm);
        margin:     var(--space-2xs) 0;
        background: var(--colour-border-default);
    }

</style>

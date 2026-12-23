<!-- Suggestions for what's being typed, such as `/` commands in a message: a list the owner's
     text field keeps the keys for. The field passes its keydown to `keydown()`, which moves
     through the list (Up, Down), picks (Enter, Tab) or closes it (Escape) and says whether it
     used the key. The owner places it (above or under the field) and filters the items; the
     first one is active whenever they change. -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface SuggestionItem {
        id:           string;
        label:        string;
        /** Secondary text on the right. */
        hint?:        string;
        /** A second line under the label. */
        description?: string;
        icon?:        string;
        /** Marks the item with a warning, with this as its tooltip. */
        warning?:     string;
    }

    interface Props {
        items:        SuggestionItem[];
        /** A small label above the items. */
        title?:       string;
        empty_label?: string;
        compact?:     boolean;
        aria_label?:  string;
        onpick:       (item: SuggestionItem) => void;
        onclose:      () => void;
    }

    let {
        items,
        title,
        empty_label: given_empty_label,
        compact     = false,
        aria_label,
        onpick,
        onclose,
    }: Props = $props();
    const empty_label = $derived(given_empty_label ?? t('No matches'));

    let active = $state(0);
    let list: HTMLDivElement | undefined = $state();

    // A new list of items starts at the first.
    $effect.pre(() => {
        void items;
        active = 0;
    });

    $effect(() => {
        list?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: 'nearest' });
    });

    /** The owner's field passes its keys here; true when the list used one. */
    export function keydown(e: KeyboardEvent): boolean {
        if (e.isComposing) return false;
        const n = items.length;
        if (e.key === 'ArrowDown' && n) active = (active + 1) % n;
        else if (e.key === 'ArrowUp' && n) active = (active - 1 + n) % n;
        else if ((e.key === 'Enter' || e.key === 'Tab') && !e.shiftKey && n) onpick(items[Math.min(active, n - 1)]);
        else if (e.key === 'Escape') onclose();
        else return false;
        e.preventDefault();
        return true;
    }

</script>

<div class="sl" class:is-compact={compact} role="listbox" aria-label={aria_label ?? title} bind:this={list}>
    {#if title}<div class="sl-title">{title}</div>{/if}
    {#each items as item, i (item.id)}
        <!-- The field keeps focus: pressing an item mustn't take it. -->
        <div
            class="sl-item"
            class:is-active={i === active}
            role="option"
            aria-selected={i === active}
            tabindex="-1"
            data-index={i}
            onpointerdown={(e) => e.preventDefault()}
            onpointermove={() => (active = i)}
            onclick={() => onpick(item)}
            onkeydown={() => {}}
        >
            {#if item.icon}<Icon icon={item.icon} size="1em" colour="var(--colour-text-secondary)" />{/if}
            <div class="sl-text">
                <div class="sl-label">{item.label}</div>
                {#if item.description}<div class="sl-desc">{item.description}</div>{/if}
            </div>
            {#if item.warning}
                <div class="sl-warn" role="img" aria-label={item.warning} data-tooltip={item.warning}><Icon icon="lucide:triangle-alert" size="1em" colour="currentColor" /></div>
            {/if}
            {#if item.hint}<div class="sl-hint">{item.hint}</div>{/if}
        </div>
    {:else}
        <div class="sl-empty">{empty_label}</div>
    {/each}
</div>

<style>

    /* Only divs for text: the base layer styles bare spans and labels. */
    .sl {
        display:        flex;
        flex-direction: column;
        max-height:     16rem;
        overflow-y:     auto;
        padding:        var(--space-2xs);
        background:     var(--colour-menu-inner);
        border:         var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius:  calc(var(--radius-xl) * var(--menu-roundness));
        box-shadow:     var(--shadow-lg);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
        line-height:    var(--font-leading-tight);
        color:          var(--colour-menu-text);
    }

    .sl-title {
        padding:        var(--space-2xs) var(--space-sm) var(--space-3xs);
        font-size:      var(--font-size-2xs);
        font-weight:    var(--font-weight-semibold);
        letter-spacing: 0.02em;
        color:          var(--colour-text-tertiary);
        user-select:    none;
    }

    .sl-item {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-xs) var(--space-sm);
        border-radius: calc(var(--radius-lg) * var(--menu-item-roundness));
        background:    var(--colour-menu-item-inner);
        color:         var(--colour-menu-item-text);
        cursor:        pointer;
        outline:       none;
    }

    .sl-item.is-active { background: var(--colour-menu-item-inner-selected); color: var(--colour-menu-item-text-selected); }

    .sl-text {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .sl-label,
    .sl-desc {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .sl-desc  { color: var(--colour-text-tertiary); font-size: 0.9em; }
    .sl-hint  { flex-shrink: 0; color: var(--colour-text-tertiary); }
    .sl-warn  { display: flex; flex-shrink: 0; color: var(--colour-feedback-warning); }
    .sl-empty { padding: var(--space-xs) var(--space-sm); color: var(--colour-text-tertiary); }

    /* Compact */

    .sl.is-compact {
        border-radius: calc(var(--radius-md) * var(--menu-roundness));
        font-size:     var(--control-compact-font-size);
    }

    .is-compact .sl-title { padding: var(--space-2xs) var(--control-compact-padding) 0; }

    .is-compact .sl-item,
    .is-compact .sl-empty {
        padding:       var(--space-2xs) var(--control-compact-padding);
        border-radius: calc(var(--control-compact-radius) * var(--menu-item-roundness));
    }

</style>

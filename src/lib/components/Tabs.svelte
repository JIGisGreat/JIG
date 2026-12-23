<script lang="ts">
    import type { Snippet } from 'svelte';
    import Icon from './Icon.svelte';

    interface TabItem {
        value:     string;
        label:     string;
        disabled?: boolean;
        /** Shown before the label; with `icon_only`, instead of it (the label is its tooltip). */
        icon?:      string;
        icon_only?: boolean;
        /** Starts a group of its own, set apart from the tabs before it. */
        group?:     boolean;
    }

    interface Props {
        items:     TabItem[];
        value?:    string;
        children?: Snippet;
        onchange?: (value: string) => void;
        /** Names the tabs, when the page has more than one set of them. */
        aria_label?: string;
        /** A column of tabs rather than a row (a sidebar's icons). */
        vertical?: boolean;
        /** Gives each tab an id, `${id_prefix}-${value}`, for a panel to be labelled by; the panel they
            show has the id `${id_prefix}-panel`. */
        id_prefix?: string;
    }

    let {
        items,
        value    = $bindable(items[0]?.value ?? ''),
        children,
        onchange,
        aria_label,
        vertical = false,
        id_prefix,
    }: Props = $props();

    // Roving tabindex, as WAI-ARIA's tabs have it: Tab enters the tabs at the one shown (the
    // first that can be chosen if none is) and the arrow keys go along them.
    const entry = $derived(items.find((i) => i.value === value && !i.disabled)?.value ?? items.find((i) => !i.disabled)?.value);

    function select(tab_value: string) {
        value = tab_value;
        onchange?.(tab_value);
    }

    // The arrow keys along the tabs (Up and Down in a column), Home and End, as WAI-ARIA's tabs
    // have them: each moves to the next tab that can be chosen and shows it.
    function keydown(e: KeyboardEvent) {
        const back = vertical ? 'ArrowUp' : 'ArrowLeft', on = vertical ? 'ArrowDown' : 'ArrowRight';
        if (![back, on, 'Home', 'End'].includes(e.key)) return;
        const tabs = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLButtonElement>('.tab-trigger:not(:disabled)')];
        if (!tabs.length) return;
        e.preventDefault();
        // Left goes to the end in a row written right to left.
        const rtl = !vertical && getComputedStyle(e.currentTarget as HTMLElement).direction === 'rtl';
        const step = e.key === on ? (rtl ? -1 : 1) : e.key === back ? (rtl ? 1 : -1) : 0;
        const at = tabs.indexOf(document.activeElement as HTMLButtonElement);
        const to = e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : (at + step + tabs.length) % tabs.length;
        tabs[to].focus();
        tabs[to].click();
    }
</script>

<div class="tabs">
    <!-- The tabs take focus (roving tabindex), the tablist doesn't: it only hears their keys. -->
    <!-- svelte-ignore a11y_interactive_supports_focus -->
    <div class="tabs-list" class:is-vertical={vertical} role="tablist" aria-label={aria_label} aria-orientation={vertical ? 'vertical' : undefined} onkeydown={keydown}>
        {#each items as item}
            {@const is_active   = value === item.value}
            {@const is_disabled = !!item.disabled}
            {#if item.group}<div class="tab-gap" aria-hidden="true"></div>{/if}
            <button
                id={id_prefix ? `${id_prefix}-${item.value}` : undefined}
                class="tab-trigger"
                class:is-active={is_active}
                class:is-disabled={is_disabled}
                class:is-icon-only={item.icon_only}
                role="tab"
                aria-selected={is_active}
                aria-controls={id_prefix ? `${id_prefix}-panel` : undefined}
                tabindex={item.value === entry ? 0 : -1}
                disabled={is_disabled || undefined}
                aria-label={item.icon_only ? item.label : undefined}
                data-tooltip={item.icon_only ? item.label : undefined}
                onclick={() => select(item.value)}
            >
                {#if item.icon}<Icon icon={item.icon} size="1em" colour="currentColor" />{/if}
                {#if !item.icon_only}<div class="tab-label">{item.label}</div>{/if}
            </button>
        {/each}
    </div>
    {#if children}
        <div class="tabs-panel">
            {@render children()}
        </div>
    {/if}
</div>

<style>

    .tabs {
        width: 100%;
    }

    .tabs-list {
        display:     flex;
        align-items: stretch;
    }

    .tab-trigger {
        display:         flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-2xs);
        flex-shrink:     0;
        background:      none;
        border:          none;
        cursor:          pointer;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-xs);
        font-weight:     var(--font-weight-semibold);
        white-space:     nowrap;
        transition:      color        var(--duration-fast) var(--ease-out),
                         background   var(--duration-fast) var(--ease-out),
                         border-color var(--duration-fast) var(--ease-out),
                         box-shadow   var(--duration-fast) var(--ease-out);
    }

    .tab-trigger.is-disabled {
        cursor:  not-allowed;
        opacity: 0.4;
    }

    /* The tabs in a well of their own, the one shown raised from it; round at a roundness of 1,
       their radius half their height (docs/library/themes.md#controls). */

    .tabs-list {
        --tab-round:   calc(0.875rem * var(--tab-roundness));
        background:    var(--colour-tab-inner);
        border-radius: calc(var(--tab-round) + var(--space-3xs));
        padding:       var(--space-3xs);
        gap:           var(--space-3xs);
        width:         fit-content;
    }

    .tab-trigger {
        height:        1.75rem;
        padding:       0 var(--space-sm);
        border-radius: var(--tab-round);
        color:         var(--colour-tab-text);
    }

    /* An icon alone is a round button, as narrow as it's high. */
    .tab-trigger.is-icon-only {
        width:           1.75rem;
        padding:         0;
        justify-content: center;
    }

    /* A column, as Blender's Properties editor's tabs, its groups set apart by a gap. */
    .tabs-list.is-vertical { flex-direction: column; }

    .tab-gap { flex: 0 0 var(--space-xs); }

    .tab-trigger:focus-visible {
        outline:    none;
        box-shadow: var(--shadow-focus-ring);
    }

    .tab-trigger:hover:not(.is-disabled):not(.is-active) {
        color: var(--colour-tab-text-selected);
    }

    .tab-trigger.is-active {
        background: var(--colour-tab-inner-selected);
        color:      var(--colour-tab-text-selected);
        box-shadow: var(--shadow-md);
    }

    /* ---- Panel ---- */

    .tabs-panel {
        padding-top: var(--space-md);
    }

</style>

<script lang="ts">

    import Icon from './Icon.svelte';
    import type { Snippet } from 'svelte';

    interface Props {
        title:     string;
        /** The title is the user's own text, not translated (`translate="no"`). */
        as_typed?: boolean;
        /** What the section is for, under its header and before its contents. */
        description?: string;
        open?:     boolean;
        /** Dense header and body, without the divider (editors, panels). */
        compact?:  boolean;
        /** The line under it; off where a card's border sets it apart (Preferences' panels). */
        divider?:  boolean;
        /** Called when the user opens or closes it. */
        ontoggle?: (open: boolean) => void;
        /** Buttons at the header's right, before the arrow (Reset All, say); clicking one doesn't
            open or close it. */
        actions?:  Snippet;
        children?: Snippet;
    }

    let {
        title,
        as_typed = false,
        description,
        open     = $bindable(false),
        compact  = false,
        divider  = true,
        ontoggle,
        actions,
        children,
    }: Props = $props();

</script>

<!-- The summary toggles `open` itself, so a parent that passes `open` stays in control. -->
<details class="cs-root" class:is-compact={compact} class:no-divider={!divider} {open}>
    <summary
        class="cs-summary"
        onclick={(e) => { e.preventDefault(); open = !open; ontoggle?.(open); }}
    >
        <span class="cs-title" translate={as_typed ? 'no' : undefined}>{title}</span>
        {#if actions}
            <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
            <span class="cs-actions" onclick={(e) => e.stopPropagation()}>{@render actions()}</span>
        {/if}
        <span class="cs-chevron" aria-hidden="true">
            <Icon icon="lucide:chevron-down" size={compact ? '0.75rem' : '1rem'} colour="var(--colour-text-secondary)" />
        </span>
    </summary>
    <div class="cs-body">
        {#if description}<div class="cs-description">{description}</div>{/if}
        {#if children}{@render children()}{/if}
    </div>
</details>

<style>

    /* The base layer styles bare details/summary (border, padding, a ">" marker); this
       component draws its own. */
    .cs-root {
        border:        none;
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        border-radius: 0;
        overflow:      visible;
    }

    .cs-summary::before { content: none; }
    .cs-summary:hover   { background: none; }
    .cs-root[open] > .cs-summary { border-bottom: none; }

    .cs-summary {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-sm);
        padding:         var(--space-md) 0;
        font-size:       inherit;
        cursor:          pointer;
        list-style:      none;
        user-select:     none;
        transition:      color var(--duration-fast) var(--ease-out);
    }

    .cs-summary::-webkit-details-marker { display: none; }

    /* The design system's focus ring, not the browser's outline. */
    .cs-summary:focus-visible {
        outline:       none;
        border-radius: var(--radius-sm);
        box-shadow:    var(--shadow-focus-ring);
    }

    .cs-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .cs-summary:hover .cs-title { color: var(--colour-primary); }

    .cs-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        margin-inline-start: auto;
        cursor:      default;
    }

    .cs-chevron {
        display:     flex;
        align-items: center;
        flex-shrink: 0;
        transition:  transform var(--duration-fast) var(--ease-out);
    }

    .cs-root[open] .cs-chevron { transform: rotate(180deg); }

    .cs-body {
        padding-bottom: var(--space-md);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
        color:          var(--colour-text-secondary);
        line-height:    var(--font-leading-relaxed);
    }

    .cs-description {
        margin-bottom: var(--space-sm);
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-tertiary);
    }

    /* Compact */

    .is-compact.cs-root, .no-divider.cs-root { border-bottom: none; }

    .is-compact .cs-summary { padding: var(--space-2xs) 0; }

    /* One line, cut short when it's longer than the room it has. */
    .is-compact .cs-title {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-size:   var(--control-compact-font-size);
        line-height: var(--font-leading-tight);
        color:       var(--control-compact-label);
    }

    .is-compact .cs-description { margin-bottom: var(--space-2xs); }

    .is-compact .cs-body {
        padding-bottom: var(--space-2xs);
        font-size:      var(--control-compact-font-size);
        line-height:    var(--font-leading-normal);
    }

</style>

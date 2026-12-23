<script lang="ts">

    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface BreadcrumbItem {
        label:    string;
        href?:    string;
        /** For in-app navigation without a URL. */
        onclick?: () => void;
    }

    interface Props {
        items:       BreadcrumbItem[];
        /** Separator before the first item too, when the trail continues something else. */
        leading?:    boolean;
        /** Dense size for toolbars: one row, earlier crumbs shortened to fit. */
        compact?:    boolean;
        aria_label?: string;
    }

    let { items, leading = false, compact = false, aria_label }: Props = $props();

</script>

{#snippet separator()}
    <li class="separator" aria-hidden="true">
        <Icon icon="lucide:chevron-right" size={compact ? '0.75rem' : 'var(--size-sm)'} colour="var(--colour-text-secondary)" />
    </li>
{/snippet}

<nav class="breadcrumb" class:is-compact={compact} aria-label={aria_label ?? t('Breadcrumb')}>
    <ol>
        {#if leading && items.length}{@render separator()}{/if}
        {#each items as item, i}
            <li>
                {#if i === items.length - 1}
                    <span class="crumb crumb-current" aria-current="page">{item.label}</span>
                {:else if item.href}
                    <a class="crumb crumb-link" href={item.href}>{item.label}</a>
                {:else if item.onclick}
                    <button type="button" class="crumb crumb-link crumb-button" onclick={item.onclick}>{item.label}</button>
                {:else}
                    <span class="crumb">{item.label}</span>
                {/if}
            </li>
            {#if i < items.length - 1}{@render separator()}{/if}
        {/each}
    </ol>
</nav>

<style>

    .breadcrumb ol {
        list-style:  none;
        padding:     0;
        margin:      0;
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-2xs);
    }

    li {
        display:     flex;
        align-items: center;
    }

    .crumb {
        font-family:  var(--font-family-body);
        font-size:    var(--font-size-sm);
        font-weight:  var(--font-weight-regular);
        color:        var(--colour-text-secondary);
        white-space:  nowrap;
        overflow:     hidden;
        text-overflow: ellipsis;
    }

    .crumb-link {
        text-decoration: none;
        transition:      color var(--duration-fast) var(--ease-out);
    }
    .crumb-link:hover { color: var(--colour-text-primary); }

    .crumb-current {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .crumb-button {
        padding:       0;
        background:    none;
        border:        none;
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .crumb-button:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    /* A div-like nav and list: the base layer styles bare nav and li. */
    .breadcrumb { padding: 0; }
    li { margin: 0; padding: 0; font-size: inherit; line-height: inherit; }

    .is-compact .crumb { font-size: var(--font-size-xs); }

    /* Compact trails sit in toolbars: one row, the earlier crumbs shrinking to an ellipsis
       before the current one does. */
    .is-compact            { min-width: 0; overflow: hidden; }
    .is-compact ol         { flex-wrap: nowrap; min-width: 0; }
    .is-compact li         { min-width: 1.5rem; flex-shrink: 1; }
    .is-compact li:last-child { flex-shrink: 0; }
    .is-compact li:last-child:not(:first-child) { max-width: 60%; }
    .is-compact .separator { min-width: 0; flex-shrink: 0; }

    .separator {
        display:     flex;
        align-items: center;
        flex-shrink: 0;
    }

</style>

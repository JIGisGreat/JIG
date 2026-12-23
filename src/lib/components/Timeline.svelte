<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon from './Icon.svelte';

    export interface TimelineItem {
        title:        string;
        date?:        string;
        description?: string;
        icon?:        string;
        variant?:     'default' | 'success' | 'info' | 'warning' | 'error';
    }

    interface Props {
        items:    TimelineItem[];
        compact?: boolean;
        /** More under an item, such as its details when it's expanded. */
        detail?:  Snippet<[TimelineItem, number]>;
    }

    let {
        items,
        compact = false,
        detail,
    }: Props = $props();

    const variant_colour: Record<string, string> = {
        default: 'var(--colour-accent)',
        success: 'var(--colour-feedback-success)',
        info:    'var(--colour-feedback-info)',
        warning: 'var(--colour-feedback-warning)',
        error:   'var(--colour-feedback-error)',
    };

</script>

<ol class="tl-list" class:tl-compact={compact}>
    {#each items as item, i}
        {@const colour = variant_colour[item.variant ?? 'default']}
        <li class="tl-item" class:tl-last={i === items.length - 1}>
            <div class="tl-dot" style="--tl-colour: {colour};">
                {#if item.icon}
                    <Icon icon={item.icon} size="0.75rem" colour="var(--colour-bg-surface)" />
                {/if}
            </div>
            <div class="tl-body">
                <div class="tl-header">
                    <span class="tl-title">{item.title}</span>
                    {#if item.date}
                        <time class="tl-date">{item.date}</time>
                    {/if}
                </div>
                {#if item.description}
                    <p class="tl-desc">{item.description}</p>
                {/if}
                {#if detail}
                    {@render detail(item, i)}
                {/if}
            </div>
        </li>
    {/each}
</ol>

<style>

    .tl-list {
        list-style: none;
        margin:     0;
        padding:    0;
        position:   relative;
    }

    /* The base layer gives every `li` a negative left margin, which put the dots past the edge of
       a narrow container such as a sidebar (23d2). */
    .tl-item {
        position:    relative;
        margin:      0;
        padding-inline-start: 2.25rem;
        padding-bottom: var(--space-lg);
    }

    .tl-compact .tl-item {
        padding-bottom: var(--space-sm);
    }

    .tl-item:not(.tl-last)::before {
        content:    '';
        position:   absolute;
        inset-inline-start:       0.6875rem;         /* (1.375rem dot / 2) - (2px line / 2) */
        top:        1.375rem;          /* below the dot */
        bottom:     0;
        width:      2px;
        background: var(--colour-border-default);
    }

    .tl-dot {
        position:        absolute;
        inset-inline-start:            0;
        top:             0.125rem;
        width:           1.375rem;
        height:          1.375rem;
        border-radius:   var(--radius-circle);
        background:      var(--tl-colour);
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        z-index:         1;
    }

    .tl-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tl-header {
        display:     flex;
        align-items: baseline;
        gap:         var(--space-sm);
        flex-wrap:   wrap;
    }

    .tl-title {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        line-height: 1.375rem;  /* align with dot height */
    }

    .tl-date {
        font-size:  var(--font-size-xs);
        color:      var(--colour-text-secondary);
        white-space: nowrap;
    }

    .tl-desc {
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
        line-height: var(--font-leading-relaxed);
    }

</style>

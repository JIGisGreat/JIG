<!-- One cell of a ListRow: its text cut short with an ellipsis, then anything after it (badges, an
     unsaved dot), or only what's given (a field to rename in). The name is `primary`; the other
     columns are quieter, numbers and dates on the right. Anything else given (`data-column`) goes
     on the cell. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import type { HTMLAttributes } from 'svelte/elements';

    interface Props extends HTMLAttributes<HTMLDivElement> {
        text?:     string;
        primary?:  boolean;
        align?:    'left' | 'right';
        children?: Snippet;
    }

    let {
        text,
        primary = false,
        align   = 'left',
        children,
        ...rest
    }: Props = $props();

</script>

<div {...rest} class="lc" class:is-primary={primary} class:is-right={align === 'right'}>
    {#if text !== undefined}
        <div class="lc-text">{text}</div>
    {/if}
    {@render children?.()}
</div>

<style>

    .lc {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-width:   0;
        color:       var(--colour-text-tertiary);
    }

    .lc.is-primary { color: var(--colour-text-primary); }
    .lc.is-right   { justify-content: flex-end; }

    /* The user's text runs its own way, cut short at its own end, in either direction. */
    .lc-text {
        unicode-bidi:  plaintext;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .lc.is-right .lc-text { flex-shrink: 0; }

</style>

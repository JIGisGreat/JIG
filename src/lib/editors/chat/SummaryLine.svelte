<!-- A summary in the conversation (docs/editors/chat/chat-editor.md#summaries): a line between
     messages, "Earlier messages summarized", unfolding to what the model was sent in their place,
     which the thread draws as a message's box (`children`). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { Snippet } from 'svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';

    interface Props {
        /** The summary, drawn while it's unfolded. */
        children: Snippet;
    }

    let { children }: Props = $props();

    let open = $state(false);

</script>

<div class="sl">
    <button type="button" class="sl-line" aria-expanded={open}
        data-tooltip={tip('What the model was sent in place of the messages before this')}
        onclick={() => (open = !open)}>
        <TreeArrow {open} />
        <div class="sl-label">{t('Earlier messages summarized')}</div>
    </button>
    {#if open}{@render children()}{/if}
</div>

<style>
    .sl { display: flex; flex-direction: column; gap: var(--space-xs); }

    .sl-line {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-2xs) 0;
        border:      none;
        background:  none;
        color:       var(--colour-text-tertiary);
        font:        inherit;
        font-size:   var(--font-size-xs);
        cursor:      pointer;
    }

    /* The line itself, to the thread's edge. */
    .sl-line::after {
        content:    '';
        flex:       1;
        border-top: var(--border-width-sm) solid var(--colour-border-default);
    }

    .sl-line:hover { color: var(--colour-text-secondary); }
    .sl-line:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }
</style>

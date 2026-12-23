<!-- A node's live text while it runs (docs/graph/nodes/writing-nodes.md#run-context), such as an
     LLM's reply as it's written. Thinking is shown above the reply, folded once the reply starts.
     Follows the end of the text unless the user has scrolled up. -->
<script lang="ts">

    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import type { NodeStream } from './run.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        stream:  NodeStream;
        running: boolean;
    }

    let { stream, running }: Props = $props();

    let box = $state<HTMLDivElement>();
    let follow = true;
    // Unfolded while the model is only thinking; the user can toggle it either way.
    let show_thinking = $state<boolean | null>(null);
    const thinking_open = $derived(show_thinking ?? (running && !stream.text));

    $effect(() => {
        void stream.text;
        void stream.thinking;
        if (box && follow) box.scrollTop = box.scrollHeight;
    });

    function scrolled() {
        if (box) follow = box.scrollHeight - box.scrollTop - box.clientHeight < 8;
    }

</script>

<div class="sv nodrag nowheel" bind:this={box} onscroll={scrolled}>
    {#if stream.thinking}
        <CollapsibleSection
            compact
            title={running && !stream.text ? t('Thinking…') : t('Thinking')}
            open={thinking_open}
            ontoggle={(open) => (show_thinking = open)}
        >
            <div class="sv-thinking">{stream.thinking}</div>
        </CollapsibleSection>
    {/if}
    {#if stream.text}
        <div class="sv-text">{stream.text}{#if running}<span class="sv-caret" aria-hidden="true">▍</span>{/if}</div>
    {/if}
</div>

<style>

    .sv {
        margin:        var(--space-2xs) var(--space-sm) 0;
        padding:       var(--space-xs);
        max-height:    14rem;
        overflow:      auto;
        border-radius: var(--radius-sm);
        background:    var(--control-compact-bg);
        cursor:        text;
        user-select:   text;
    }

    .sv-text,
    .sv-thinking {
        white-space: pre-wrap;
        word-break:  break-word;
    }

    .sv-thinking {
        color:         var(--colour-text-tertiary);
        font-style:    italic;
    }

    .sv-caret {
        color:     var(--ne-node-active);
        animation: sv-blink 1s steps(1) infinite;
    }

    @keyframes sv-blink { 50% { opacity: 0; } }

    :global(:root[data-motion='reduce']) .sv-caret { animation: none; }

</style>

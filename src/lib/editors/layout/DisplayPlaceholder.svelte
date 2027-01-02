<!-- What a display draws before it has a value
     (docs/editors/layout-editor/components/display.md#placeholders): a box the size it will be, so nothing
     moves when the value comes (an Audio Player fed a song not yet made, an Image a picture not yet
     drawn). Its icon, and in Edit mode what's missing; or what's given, dimmed and out of reach
     (the player itself, with nothing to play). -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon from '#lib/components/Icon.svelte';

    interface Props {
        icon:      string;
        /** What's missing, said in Edit mode. */
        label?:    string;
        /** Its size, as the display's: an aspect ratio and a width. */
        style?:    string;
        children?: Snippet;
    }

    let { icon, label, style, children }: Props = $props();

</script>

{#if children}
    <div class="dph-own" inert>{@render children()}</div>
{:else}
    <div class="dph" {style} aria-hidden="true">
        <Icon {icon} size="1.25rem" colour="currentColor" />
        {#if label}<div class="dph-label">{label}</div>{/if}
    </div>
{/if}

<style>

    .dph {
        box-sizing:      border-box;
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-3xs);
        min-height:      2.5rem;
        border:          var(--border-width-sm) dashed var(--colour-border-default);
        border-radius:   var(--radius-md);
        background:      color-mix(in srgb, var(--colour-text-primary) 4%, transparent);
        color:           var(--colour-text-tertiary);
        font-size:       var(--font-size-xs);
    }

    .dph-own { opacity: 0.5; }

</style>

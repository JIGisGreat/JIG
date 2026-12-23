<!-- Where a fixed-size page is, over the canvas's lower end
     (docs/editors/layout-editor/pages.md#placing-on-a-page): its size, and for a Layout's page its
     number, with buttons to the page before and after. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import type { PageSize } from './layouts.svelte.ts';

    interface Props {
        size:   PageSize | null;
        /** A Layout's page shown, from 0; -1 for another type. */
        at:     number;
        count:  number;
        onturn: (by: number) => void;
    }

    let { size, at, count, onturn }: Props = $props();

    const note = $derived(
        !size ? '' : at >= 0
            ? t('Page {n} of {count} · {w} × {h} pixels', { n: at + 1, count, w: size.w, h: size.h })
            : t('{w} × {h} pixels', { w: size.w, h: size.h })
    );

</script>

<div class="pb view-panel win-chrome">
    {#if at >= 0}
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-left" aria_label={t('Page Before')} tooltip={tip('The page before (Page Up)')} disabled={at <= 0} onclick={() => onturn(-1)} />
    {/if}
    <span class="pb-note">{note}</span>
    {#if at >= 0}
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-right" aria_label={t('Page After')} tooltip={tip('The page after (Page Down)')} disabled={at >= count - 1} onclick={() => onturn(1)} />
    {/if}
</div>

<style>

    .pb {
        position:         absolute;
        inset-block-end:  var(--space-md);
        inset-inline-end: var(--space-md);
        z-index:          var(--z-raised);
        display:          flex;
        align-items:      center;
        gap:              var(--space-2xs);
        padding:          0 var(--space-2xs);
        background:       var(--colour-bg-surface);
    }

    .pb-note {
        padding:   var(--space-2xs) var(--space-xs);
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-xs);
    }

</style>

<script lang="ts">

    /* A screen's lines over something, as an old monitor's: thin lines of the colour given across
       it, still, or with a brighter band rolling down through them as a picture out of step does.
       Drawn in CSS; under Reduce Motion the band stays still. */

    import type { SizeList } from "../config/properties.ts";

    interface Props {
        /** How far apart the lines are, each half that thick. */
        size?:    SizeList;
        /** A band rolling down through the lines. */
        moving?:  boolean;
        colour?:  string;
        opacity?: string;
        /** Fill the nearest positioned ancestor (an editor area, say) instead of the viewport. */
        contained?: boolean;
    }

    let {
        size    = 'md',
        moving  = false,
        colour  = 'var(--colour-primary)',
        opacity = 'var(--opacity-10)',
        contained = false,
    }: Props = $props();

</script>

<div
    class="scan-wrap scan-{size}"
    class:is-contained={contained}
    style="--scan-colour: {colour}; opacity: {opacity}"
    aria-hidden="true"
>
    {#if moving}<div class="scan-band"></div>{/if}
</div>

<style>

    .scan-wrap {
        --scan-gap:     0.25rem;
        position:       fixed;
        inset:          0;
        overflow:       hidden;
        pointer-events: none;
        z-index:        var(--z-below);
        background:     repeating-linear-gradient(
            to bottom,
            var(--scan-colour) 0 calc(var(--scan-gap) / 2),
            transparent calc(var(--scan-gap) / 2) var(--scan-gap)
        );
    }

    .scan-sm { --scan-gap: 0.1875rem; }
    .scan-lg { --scan-gap: 0.375rem; }

    .is-contained { position: absolute; }

    .scan-band {
        position:    absolute;
        inset-inline: 0;
        inset-block-start: 0;
        block-size:  25%;
        background:  linear-gradient(to bottom, transparent, var(--scan-colour), transparent);
        opacity:     0.6;
        animation:   scan-roll 8s linear infinite;
    }

    @keyframes scan-roll {
        from { transform: translateY(-100%); }
        to   { transform: translateY(400%); }
    }

    :global(:root[data-motion='reduce']) .scan-band { animation: none; transform: translateY(150%); }
    /* A published page has no `data-motion`: there the reader's system asks for less
     * (docs/library/sites/publishing.md#background-effects). */
    @media (prefers-reduced-motion: reduce) { .scan-band { animation: none; transform: translateY(150%); } }

</style>

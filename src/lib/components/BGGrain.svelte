<script lang="ts">

    /* A film's grain over something: specks of the colour given, each as strong as chance has it,
       still, or moving as film's does, a new grain some 24 times a second. Drawn on a canvas from a
       few tiles of noise made once, the opacity the canvas's own; under Reduce Motion it stays
       still. */

    import type { SizeList } from "../config/properties.ts";
    import { untrack } from 'svelte';
    import { reduced } from './motion.svelte.ts';
    import { canvasScale } from './canvas-scale.svelte.ts';
    import type { Running } from './effects/host.ts';
    import { grain } from './effects/grain.ts';

    interface Props {
        /** A speck's size. */
        size?:    SizeList;
        /** A new grain many times a second, as film's, or one that stays. */
        moving?:  boolean;
        colour?:  string;
        opacity?: string;
        /** Fill the nearest positioned ancestor (an editor area, say) instead of the viewport. */
        contained?: boolean;
        /** Stop moving: out of sight, as the window's hidden or the area's off screen. */
        paused?:    boolean;
    }

    let {
        size    = 'md',
        moving  = true,
        colour  = 'var(--colour-primary)',
        opacity = 'var(--opacity-10)',
        contained = false,
        paused    = false,
    }: Props = $props();

    let canvas = $state<HTMLCanvasElement>();
    let run: Running | null = null;

    // Drawn by the same code a published page's script draws it with (./effects/grain.ts).
    $effect(() => {
        const el = canvas;
        if (!el) return;
        const r = untrack(() => grain({ el, settings: () => ({ size, moving }), calm: () => paused || reduced(), still: reduced, at: canvasScale() }));
        run = r;
        return () => {
            r?.stop();
            run = null;
        };
    });

    // What it's drawn at, the screen's density and Resolution Scale, followed (E77).
    $effect(() => {
        const now = canvasScale();
        untrack(() => run?.rescaled(now));
    });
    $effect(() => {
        void [paused, reduced()];
        untrack(() => run?.woken());
    });
    $effect(() => {
        void [size, moving, colour];
        untrack(() => run?.changed());
    });

</script>

<canvas
    bind:this={canvas}
    class="grain-wrap"
    class:is-contained={contained}
    style="color: {colour}; opacity: {opacity}"
    aria-hidden="true"
></canvas>

<style>

    .grain-wrap {
        position:       fixed;
        inset:          0;
        inline-size:    100%;
        block-size:     100%;
        pointer-events: none;
        z-index:        var(--z-below);
    }

    .is-contained { position: absolute; }

</style>

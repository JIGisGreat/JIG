<script lang="ts">

    /* Flakes drifting down behind something, each swaying as it falls, the larger nearer and
       faster, blown sideways when there's wind, gusting now and then. Drawn on a canvas in the
       colour given, the opacity the canvas's own; under Reduce Motion they're drawn once and stay
       still. */

    import type { SizeList } from "../config/properties.ts";
    import { untrack } from 'svelte';
    import { reduced } from './motion.svelte.ts';
    import { canvasScale } from './canvas-scale.svelte.ts';
    import type { Running } from './effects/host.ts';
    import { snow } from './effects/snow.ts';

    type Speed  = 'slow' | 'normal' | 'fast';
    type Amount = 'sparse' | 'normal' | 'dense';
    type Wind   = 'none' | 'left' | 'right';

    interface Props {
        size?:    SizeList;
        speed?:   Speed;
        amount?:  Amount;
        /** Which way the wind blows the flakes, as the screen has it. */
        wind?:    Wind;
        colour?:  string;
        opacity?: string;
        /** Fill the nearest positioned ancestor (an editor area, say) instead of the viewport. */
        contained?: boolean;
        /** Stop moving: out of sight, as the window's hidden or the area's off screen. */
        paused?:    boolean;
    }

    let {
        size    = 'md',
        speed   = 'normal',
        amount  = 'normal',
        wind    = 'none',
        colour  = 'var(--colour-primary)',
        opacity = 'var(--opacity-40)',
        contained = false,
        paused    = false,
    }: Props = $props();

    let canvas = $state<HTMLCanvasElement>();
    let run: Running | null = null;

    // Drawn by the same code a published page's script draws it with (./effects/snow.ts).
    $effect(() => {
        const el = canvas;
        if (!el) return;
        const r = untrack(() => snow({ el, settings: () => ({ size, speed, amount, wind }), calm: () => paused || reduced(), still: reduced, at: canvasScale() }));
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
        void [size, speed, amount, wind, colour];
        untrack(() => run?.changed());
    });

</script>

<canvas
    bind:this={canvas}
    class="snow-wrap"
    class:is-contained={contained}
    style="color: {colour}; opacity: {opacity}"
    aria-hidden="true"
></canvas>

<style>

    .snow-wrap {
        position:       fixed;
        inset:          0;
        inline-size:    100%;
        block-size:     100%;
        pointer-events: none;
        z-index:        var(--z-below);
    }

    .is-contained { position: absolute; }

</style>

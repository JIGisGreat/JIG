<script lang="ts">

    /* Drops falling behind something, each a streak fading in from its tail, that splash as they
       land. Drawn on a canvas in the colour given, the opacity the canvas's own (a splash twice a
       streak's); under Reduce Motion the drops hang still, part of the way down, and none splash. */

    import type { SizeList } from "../config/properties.ts";
    import { untrack } from 'svelte';
    import { reduced } from './motion.svelte.ts';
    import { canvasScale } from './canvas-scale.svelte.ts';
    import type { Running } from './effects/host.ts';
    import { DROPS, rain } from './effects/rain.ts';

    type Speed    = 'slow' | 'normal' | 'fast';
    type Amount   = 'sparse' | 'normal' | 'dense';
    type Splatter = 'on' | 'off';

    interface Props {
        speed?:    Speed;
        amount?:   Amount;
        size?:     SizeList;
        splatter?: Splatter;
        colour?:   string;
        opacity?:  string;
        /** Fall within the nearest positioned ancestor (an editor area, say) instead of the
            viewport. */
        contained?: boolean;
        /** Stop moving: out of sight, as the window's hidden or the area's off screen. */
        paused?:    boolean;
    }

    let {
        speed    = 'normal',
        amount   = 'normal',
        size     = 'md',
        splatter = 'on',
        colour   = 'var(--colour-accent)',
        opacity  = 'var(--opacity-20)',
        contained = false,
        paused    = false,
    }: Props = $props();

    let canvas = $state<HTMLCanvasElement>();
    let run: Running | null = null;

    // Drawn by the same code a published page's script draws it with (./effects/rain.ts).
    $effect(() => {
        const el = canvas;
        if (!el) return;
        const r = untrack(() => rain({ el, settings: () => ({ size, speed, amount, splatter }), calm: () => paused || reduced(), still: reduced, at: canvasScale() }));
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
        void [size, speed, amount, splatter, colour];
        untrack(() => run?.changed());
    });

</script>

<canvas
    bind:this={canvas}
    class="rain-wrap"
    class:is-contained={contained}
    data-drops={DROPS[amount]}
    style="color: {colour}; opacity: min(1, calc({opacity} * 2))"
    aria-hidden="true"
></canvas>

<style>

    .rain-wrap {
        position:       fixed;
        inset:          0;
        inline-size:    100%;
        block-size:     100%;
        pointer-events: none;
        z-index:        var(--z-below);
    }

    .is-contained { position: absolute; }

</style>

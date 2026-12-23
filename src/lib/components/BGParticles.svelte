<script lang="ts">

    /* Points drifting behind something, joined by lines when near, that can follow the pointer or
       move away from it while it's over the box, as strongly as asked; each the size given, or
       one of its own around it. Drawn on a canvas in the colour given, the
       opacity the canvas's own; under Reduce Motion they're drawn once and stay still. */

    import type { SizeList } from "../config/properties.ts";
    import { untrack } from 'svelte';
    import { reduced } from './motion.svelte.ts';
    import { canvasScale } from './canvas-scale.svelte.ts';
    import type { Running } from './effects/host.ts';
    import { particles } from './effects/particles.ts';

    type Speed   = 'slow' | 'normal' | 'fast';
    type Amount  = 'sparse' | 'normal' | 'dense';
    type Pointer = 'none' | 'attract' | 'repel';

    interface Props {
        size?:    SizeList;
        speed?:   Speed;
        amount?:  Amount;
        /** What the pointer does while it's over the box. */
        pointer?: Pointer;
        /** How far the pointer reaches and how hard it pulls or pushes, 0–100. */
        strength?: number;
        /** Each point a size of its own, from under half the size given to nearly twice it. */
        varied?:  boolean;
        /** Join points that are near each other. */
        lines?:   boolean;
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
        pointer = 'none',
        strength = 50,
        varied  = false,
        lines   = true,
        colour  = 'var(--colour-primary)',
        opacity = 'var(--opacity-30)',
        contained = false,
        paused    = false,
    }: Props = $props();

    let canvas = $state<HTMLCanvasElement>();
    let run: Running | null = null;

    // Drawn by the same code a published page's script draws it with (./effects/particles.ts).
    $effect(() => {
        const el = canvas;
        if (!el) return;
        const r = untrack(() => particles({ el, settings: () => ({ size, speed, amount, pointer, strength, varied, lines }), calm: () => paused || reduced(), still: reduced, at: canvasScale() }));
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
        void [size, speed, amount, pointer, strength, varied, lines, colour];
        untrack(() => run?.changed());
    });

</script>

<canvas
    bind:this={canvas}
    class="particles-wrap"
    class:is-contained={contained}
    style="color: {colour}; opacity: {opacity}"
    aria-hidden="true"
></canvas>

<style>

    .particles-wrap {
        position:       fixed;
        inset:          0;
        inline-size:    100%;
        block-size:     100%;
        pointer-events: none;
        z-index:        var(--z-below);
    }

    .is-contained { position: absolute; }

</style>

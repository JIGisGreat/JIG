<script lang="ts">

    /* Columns of characters falling behind something, the leading one brightest and the rest
       fading behind it, now and then changing as they fall. The characters are digits, letters,
       symbols, icons or a text of the user's own, any of them together; the text reads down each
       column in order. Drawn on a canvas in the colour given, the opacity the canvas's own; under
       Reduce Motion they're drawn once and stay still. */

    import type { SizeList } from "../config/properties.ts";
    import { untrack } from 'svelte';
    import { reduced } from './motion.svelte.ts';
    import { canvasScale } from './canvas-scale.svelte.ts';
    import { code, type Characters } from './effects/code.ts';
    import type { Running } from './effects/host.ts';
    import { iconDocument } from './Icon.svelte';

    type Speed      = 'slow' | 'normal' | 'fast';
    type Amount     = 'sparse' | 'normal' | 'dense';

    interface Props {
        size?:       SizeList;
        speed?:      Speed;
        amount?:     Amount;
        /** Which characters fall, any of them together. */
        characters?: Characters[];
        /** The text of the user's own that falls when `text` is one of the characters. */
        text?:       string;
        colour?:     string;
        opacity?:    string;
        /** Fill the nearest positioned ancestor (an editor area, say) instead of the viewport. */
        contained?:  boolean;
        /** Stop moving: out of sight, as the window's hidden or the area's off screen. */
        paused?:     boolean;
    }

    let {
        size       = 'md',
        speed      = 'normal',
        amount     = 'normal',
        characters = ['digits', 'letters'],
        text       = 'JIG',
        colour     = 'var(--colour-accent)',
        opacity    = 'var(--opacity-30)',
        contained  = false,
        paused     = false,
    }: Props = $props();

    let canvas = $state<HTMLCanvasElement>();
    let run: Running | null = null;

    // Drawn by the same code a published page's script draws it with (./effects/code.ts).
    $effect(() => {
        const el = canvas;
        if (!el) return;
        const r = untrack(() => code({
            el, settings: () => ({ size, speed, amount, characters, text }), calm: () => paused || reduced(), still: reduced, at: canvasScale(), icon: iconDocument
        }));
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
        // The characters by what they are: a new list of the same ones is no change.
        void [size, speed, amount, characters.join(','), text, colour];
        untrack(() => run?.changed());
    });

</script>

<canvas
    bind:this={canvas}
    class="code-wrap"
    class:is-contained={contained}
    style="color: {colour}; opacity: {opacity}"
    aria-hidden="true"
></canvas>

<style>

    .code-wrap {
        position:       fixed;
        inset:          0;
        inline-size:    100%;
        block-size:     100%;
        pointer-events: none;
        z-index:        var(--z-below);
        font-family:    var(--font-family-mono);
    }

    .is-contained { position: absolute; }

</style>

<!-- What's behind an editor (docs/editors/window/backgrounds.md): a picture, blurred and faded
     into the editor's colour, with its effects drawn over it, bottom to top (7c98). Fills its container; behind an
     area's editor, or a dashboard's widgets, and a page's effects with no picture of its own
     (`editors/layout/SurfaceEffects.svelte`). -->
<script lang="ts">

    import { iconDocument } from '#lib/components/Icon.svelte';
    import { ICONS } from '#lib/components/effects/code.ts';
    import { canvasSettings, CANVAS_EFFECTS, drawn, type DrawnLayer, type EffectLayer as Layer } from './effect-layers.ts';
    import EffectLayer from './EffectLayer.svelte';
    import { blurFilter, blurReach } from './picture-look.ts';

    interface Props {
        /** The picture's URL. */
        picture: string | null;
        dim:     number;
        blur:    number;
        layers:  Layer[];
        /** The picture's Size, Position and Repeat as an inline style, when not Cover and centred
            (a page's Fixed picture, `editors/layout/background.ts`). */
        fit?:    string;
        /** Each canvas effect marked with its settings, for a published page's script to draw
            (docs/library/sites/publishing.md#background-effects). */
        marked?: boolean;
    }

    let { picture, dim, blur, fit = '', layers, marked = false }: Props = $props();

    /** A canvas layer's marks: which effect, its settings, and Falling Code's icons in
        `currentColor`, which the site's script can't load. */
    function marks(layer: DrawnLayer): Record<string, string> {
        if (!marked || !CANVAS_EFFECTS.has(layer.effect)) return {};
        const out: Record<string, string> = { 'data-jig-effect': layer.effect, 'data-jig-settings': JSON.stringify(canvasSettings(layer)) };
        if (layer.effect === 'code' && layer.characters.includes('icons')) {
            out['data-jig-icons'] = JSON.stringify(Object.fromEntries(ICONS.map((n) => [n, iconDocument(n, 'currentColor') ?? ''])));
        }
        return out;
    }

    let box = $state<HTMLDivElement>();
    /** On screen, and the window shown: the effects move only then. */
    let onScreen = $state(true);
    let shown = $state(!document.hidden);
    const paused = $derived(!onScreen || !shown);
    // Whether there are effects, not which: a change to them keeps the observer.
    const moving = $derived(layers.length > 0);

    // Effects stop while they can't be seen: the window hidden, or the area off screen (a
    // canvas's window panned out of view, a dashboard scrolled away).
    $effect(() => {
        if (!box || !moving) return;
        const seen = new IntersectionObserver((entries) => {
            onScreen = entries[entries.length - 1].isIntersecting;
        });
        seen.observe(box);
        const shows = () => { shown = !document.hidden; };
        document.addEventListener('visibilitychange', shows);
        return () => {
            seen.disconnect();
            document.removeEventListener('visibilitychange', shows);
        };
    });

</script>

<!-- Published, the page is drawn once and taken: nothing is marked paused, for the site to keep. -->
<div class="bd" class:is-paused={paused && !marked} bind:this={box} aria-hidden="true">
    {#if picture}
        <!-- Blurring softens the edges too, so the picture reaches past them. -->
        <div class="bd-picture" style="background-image: url('{picture}'); filter: {blurFilter(blur)}; inset: {-blurReach(blur)}px; {fit}"></div>
        {#if dim}
            <div class="bd-dim" style="opacity: {dim / 100};"></div>
        {/if}
    {/if}
    {#each layers as layer (layer.id)}
        {@const d = drawn(layer)}
        <div class="bd-layer" {...marks(d)}><EffectLayer layer={d} {paused} /></div>
    {/each}
</div>

<style>

    .bd {
        position:       absolute;
        inset:          0;
        overflow:       hidden;
        pointer-events: none;
    }

    .bd-picture {
        position:            absolute;
        background-size:     cover;
        background-position: center;
        background-repeat:   no-repeat;
    }

    /* Into the editor's own colour, so dimming darkens in the dark theme and lightens in the
       light one, and text over it reads in both. */
    .bd-dim {
        position:   absolute;
        inset:      0;
        background: var(--colour-bg-base);
    }

    /* Out of sight: the effects drawn in CSS stop too, where they are. */
    .is-paused :global(*) { animation-play-state: paused !important; }

    /* Its own stacking context: the design system's effects sit at `--z-below`, which would
       otherwise put them under the picture (7c98). */
    .bd-layer {
        position:  absolute;
        inset:     0;
        isolation: isolate;
    }

</style>

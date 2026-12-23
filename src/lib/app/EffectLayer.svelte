<!-- One layer of a background's effects (docs/editors/window/backgrounds.md#effect-settings),
     filling its container: behind an area's editor, or over a dashboard's picture, drawn with its
     layer. -->
<script lang="ts">

    import BGCode from '#lib/components/BGCode.svelte';
    import BGGrid from '#lib/components/BGGrid.svelte';
    import BGGradient from '#lib/components/BGGradient.svelte';
    import BGGrain from '#lib/components/BGGrain.svelte';
    import BGParticles from '#lib/components/BGParticles.svelte';
    import BGRain from '#lib/components/BGRain.svelte';
    import BGScanlines from '#lib/components/BGScanlines.svelte';
    import BGSnow from '#lib/components/BGSnow.svelte';
    import { effectColour, type DrawnLayer } from './effect-layers.ts';

    interface Props {
        /** The effect and every setting it's drawn with. */
        layer: DrawnLayer;
        /** Out of sight: what moves stops (docs/editors/window/backgrounds.md#effect-settings). */
        paused?: boolean;
    }

    let { layer, paused = false }: Props = $props();

    const colour = $derived(effectColour(layer.colour));
    const opacity = $derived(String(layer.opacity / 100));

</script>

{#if layer.effect === 'grid'}
    <BGGrid contained type="line" size={layer.size} pulses={layer.pulses} {colour} {opacity} />
{:else if layer.effect === 'dots'}
    <BGGrid contained type="dot" size={layer.size} twinkle={layer.twinkle} {colour} {opacity} />
{:else if layer.effect === 'gradient'}
    <BGGradient contained direction={layer.direction} {colour} {opacity} />
{:else if layer.effect === 'rain'}
    <BGRain contained {paused} size={layer.size} speed={layer.speed} amount={layer.amount} splatter={layer.splatter ? 'on' : 'off'} {colour} {opacity} />
{:else if layer.effect === 'particles'}
    <BGParticles contained {paused} size={layer.size} speed={layer.speed} amount={layer.amount} pointer={layer.pointer} strength={layer.strength} varied={layer.varied} lines={layer.lines} {colour} {opacity} />
{:else if layer.effect === 'code'}
    <BGCode contained {paused} size={layer.size} speed={layer.speed} amount={layer.amount} characters={layer.characters} text={layer.text} {colour} {opacity} />
{:else if layer.effect === 'snow'}
    <BGSnow contained {paused} size={layer.size} speed={layer.speed} amount={layer.amount} wind={layer.wind} {colour} {opacity} />
{:else if layer.effect === 'grain'}
    <BGGrain contained {paused} size={layer.size} moving={layer.moving} {colour} {opacity} />
{:else if layer.effect === 'scanlines'}
    <BGScanlines contained size={layer.size} moving={layer.moving} {colour} {opacity} />
{/if}
